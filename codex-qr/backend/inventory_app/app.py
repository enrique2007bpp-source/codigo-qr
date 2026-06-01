from datetime import timedelta

from flask import Flask, jsonify, make_response, request, session
from werkzeug.exceptions import HTTPException

from .audit import audit_event, configure_audit_logger
from .config import load_config
from .qr import qr_png_response
from .security import (
    api_error,
    apply_cors_headers,
    apply_security_headers,
    client_ip,
    generate_csrf_token,
    is_authenticated,
    login_throttle,
    require_auth,
    require_csrf,
    require_rate_limit,
    verify_password,
)
from .storage import DuplicateEquipmentError, EquipmentNotFoundError, JsonDocumentStore
from .supabase_storage import SupabaseDocumentStore
from .validation import ValidationError, normalize_equipment_id, validate_equipment_payload


def create_app(config_override: dict | None = None) -> Flask:
    loaded = load_config()
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=loaded.secret_key,
        ADMIN_USERNAME=loaded.admin_username,
        ADMIN_PASSWORD_HASH=loaded.admin_password_hash,
        FRONTEND_ORIGIN=loaded.frontend_origin,
        PUBLIC_FRONTEND_BASE_URL=loaded.public_frontend_base_url,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=loaded.session_cookie_secure,
        SESSION_COOKIE_SAMESITE=loaded.session_cookie_samesite,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=loaded.session_minutes),
        MAX_CONTENT_LENGTH=loaded.max_json_bytes,
        JSON_SORT_KEYS=True,
    )
    if config_override:
        app.config.update(config_override)

    configure_audit_logger(loaded.audit_log_path)
    if loaded.storage_backend == "supabase":
        store = SupabaseDocumentStore(
            url=loaded.supabase_url,
            service_role_key=loaded.supabase_service_role_key,
            table_name=loaded.supabase_table,
            public_base_url=loaded.public_frontend_base_url,
        )
    else:
        store = JsonDocumentStore(
            data_path=loaded.data_path,
            backup_dir=loaded.backup_dir,
            public_base_url=loaded.public_frontend_base_url,
        )
    app.extensions["equipment_store"] = store

    @app.after_request
    def after_request(response):
        return apply_cors_headers(apply_security_headers(response))

    @app.route("/api/<path:_path>", methods=["OPTIONS"])
    def cors_preflight(_path):
        return make_response("", 204)

    @app.errorhandler(413)
    def too_large(_error):
        return api_error("payload_too_large", "Request body is too large", 413)

    @app.errorhandler(404)
    def not_found(_error):
        return api_error("not_found", "Resource not found", 404)

    @app.errorhandler(Exception)
    def unexpected_error(error):
        if isinstance(error, HTTPException):
            return api_error("http_error", error.description, error.code or 500)
        app.logger.exception("Unhandled application error")
        audit_event("exception", "failure", error=error.__class__.__name__)
        return api_error("internal_error", "Unexpected server error", 500)

    @app.get("/health")
    def health():
        return jsonify({"status": "healthy"})

    @app.get("/api/session")
    def session_status():
        authenticated = is_authenticated()
        return jsonify(
            {
                "data": {
                    "authenticated": authenticated,
                    "username": session.get("username") if authenticated else None,
                    "csrf_token": session.get("csrf_token") if authenticated else None,
                }
            }
        )

    @app.post("/api/login")
    @require_rate_limit(limit=10, window_seconds=300, scope="login")
    def login():
        throttle_key = f"{client_ip()}:admin"
        if login_throttle.is_locked(throttle_key):
            audit_event("login", "blocked")
            return api_error("login_locked", "Too many failed login attempts", 429)

        payload = request.get_json(silent=True) or {}
        username = str(payload.get("username", ""))
        password = str(payload.get("password", ""))

        valid_username = username == app.config["ADMIN_USERNAME"]
        valid_password = verify_password(password, app.config["ADMIN_PASSWORD_HASH"])
        if not (valid_username and valid_password):
            login_throttle.record_failure(throttle_key)
            audit_event("login", "failure", username=username[:64])
            return api_error("invalid_credentials", "Invalid username or password", 401)

        session.clear()
        session.permanent = True
        session["admin_authenticated"] = True
        session["username"] = app.config["ADMIN_USERNAME"]
        csrf_token = generate_csrf_token()
        login_throttle.reset(throttle_key)
        audit_event("login", "success")
        return jsonify({"data": {"authenticated": True, "csrf_token": csrf_token}})

    @app.post("/api/logout")
    @require_auth
    @require_csrf
    def logout():
        audit_event("logout", "success")
        session.clear()
        return jsonify({"data": {"authenticated": False}})

    @app.get("/api/equipment")
    @require_auth
    @require_rate_limit(limit=120, window_seconds=60, scope="equipment_search")
    def search_equipment():
        query = request.args.get("q", "")
        try:
            limit = min(max(int(request.args.get("limit", "25")), 1), 50)
        except ValueError:
            return api_error("validation_error", "Invalid search limit", 422)
        results = store.search(query=query, limit=limit)
        audit_event("equipment.search", "success", count=len(results))
        return jsonify({"data": results, "meta": {"count": len(results), "limit": limit}})

    @app.get("/api/equipment/<equipment_id>")
    @require_auth
    @require_rate_limit(limit=120, window_seconds=60, scope="equipment_get")
    def get_equipment(equipment_id):
        try:
            normalized_id = normalize_equipment_id(equipment_id)
            record = store.get(normalized_id)
        except ValidationError:
            return api_error("not_found", "Equipment not found", 404)
        except EquipmentNotFoundError:
            audit_event("equipment.get", "not_found", equipment_id=equipment_id[:32])
            return api_error("not_found", "Equipment not found", 404)

        audit_event("equipment.get", "success", equipment_id=normalized_id)
        return jsonify({"data": record})

    @app.post("/api/equipment")
    @require_auth
    @require_csrf
    @require_rate_limit(limit=60, window_seconds=60, scope="equipment_create")
    def create_equipment():
        try:
            equipment_id, fields = validate_equipment_payload(request.get_json(silent=True), True)
            record = store.create(equipment_id, fields)
        except ValidationError as exc:
            return api_error(
                "validation_error",
                "Request validation failed",
                422,
                [{"field": exc.field, "message": exc.message}],
            )
        except DuplicateEquipmentError:
            return api_error("duplicate_id", "Equipment ID already exists", 409)

        audit_event("equipment.create", "success", equipment_id=record["id"])
        response = jsonify({"data": record})
        response.status_code = 201
        response.headers["Location"] = f"/api/equipment/{record['id']}"
        return response

    @app.put("/api/equipment/<equipment_id>")
    @require_auth
    @require_csrf
    @require_rate_limit(limit=60, window_seconds=60, scope="equipment_update")
    def update_equipment(equipment_id):
        try:
            normalized_id = normalize_equipment_id(equipment_id)
            _, fields = validate_equipment_payload(request.get_json(silent=True), False)
            record = store.update(normalized_id, fields)
        except ValidationError as exc:
            return api_error(
                "validation_error",
                "Request validation failed",
                422,
                [{"field": exc.field, "message": exc.message}],
            )
        except EquipmentNotFoundError:
            return api_error("not_found", "Equipment not found", 404)

        audit_event("equipment.update", "success", equipment_id=normalized_id)
        return jsonify({"data": record})

    @app.delete("/api/equipment/<equipment_id>")
    @require_auth
    @require_csrf
    @require_rate_limit(limit=30, window_seconds=60, scope="equipment_delete")
    def delete_equipment(equipment_id):
        try:
            normalized_id = normalize_equipment_id(equipment_id)
            store.delete(normalized_id)
        except ValidationError:
            return api_error("not_found", "Equipment not found", 404)
        except EquipmentNotFoundError:
            return api_error("not_found", "Equipment not found", 404)

        audit_event("equipment.delete", "success", equipment_id=normalized_id)
        return "", 204

    @app.get("/api/equipment/<equipment_id>/qr")
    @require_auth
    @require_rate_limit(limit=120, window_seconds=60, scope="equipment_qr")
    def equipment_qr(equipment_id):
        try:
            normalized_id = normalize_equipment_id(equipment_id)
            record = store.get(normalized_id)
        except (ValidationError, EquipmentNotFoundError):
            return api_error("not_found", "Equipment not found", 404)
        audit_event("equipment.qr", "success", equipment_id=normalized_id)
        return qr_png_response(
            record["qr_url"],
            f"{normalized_id}.png",
            as_attachment=request.args.get("download") == "1",
        )

    return app
