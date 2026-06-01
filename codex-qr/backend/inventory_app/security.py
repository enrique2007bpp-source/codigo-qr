import hmac
import secrets
import time
from collections import defaultdict, deque
from functools import wraps
from typing import Callable

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from flask import Response, current_app, jsonify, request, session


password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)


class SlidingWindowRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.time()
        bucket = self._hits[key]
        while bucket and bucket[0] <= now - window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


class LoginThrottle:
    def __init__(self) -> None:
        self._failures: dict[str, tuple[int, float]] = {}

    def is_locked(self, key: str) -> bool:
        count, last_failure = self._failures.get(key, (0, 0.0))
        if count < 5:
            return False
        return time.time() < last_failure + min(900, 2 ** min(count, 10))

    def record_failure(self, key: str) -> None:
        count, _ = self._failures.get(key, (0, 0.0))
        self._failures[key] = (count + 1, time.time())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)


rate_limiter = SlidingWindowRateLimiter()
login_throttle = LoginThrottle()


def client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return request.remote_addr or "unknown"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, ValueError):
        return False


def generate_csrf_token() -> str:
    token = secrets.token_urlsafe(32)
    session["csrf_token"] = token
    return token


def is_authenticated() -> bool:
    return bool(session.get("admin_authenticated")) and session.get("username") == current_app.config[
        "ADMIN_USERNAME"
    ]


def require_auth(handler: Callable) -> Callable:
    @wraps(handler)
    def wrapper(*args, **kwargs):
        if not is_authenticated():
            return api_error("unauthorized", "Authentication required", 401)
        return handler(*args, **kwargs)

    return wrapper


def require_csrf(handler: Callable) -> Callable:
    @wraps(handler)
    def wrapper(*args, **kwargs):
        expected = session.get("csrf_token", "")
        provided = request.headers.get("X-CSRF-Token", "")
        if not expected or not hmac.compare_digest(expected, provided):
            return api_error("csrf_failed", "CSRF token missing or invalid", 403)
        return handler(*args, **kwargs)

    return wrapper


def require_rate_limit(limit: int, window_seconds: int, scope: str) -> Callable:
    def decorator(handler: Callable) -> Callable:
        @wraps(handler)
        def wrapper(*args, **kwargs):
            key = f"{scope}:{client_ip()}:{session.get('username', 'anonymous')}"
            if not rate_limiter.allow(key, limit, window_seconds):
                return api_error("rate_limited", "Too many requests", 429)
            return handler(*args, **kwargs)

        return wrapper

    return decorator


def api_error(code: str, message: str, status: int, details: list[dict] | None = None):
    payload = {"error": {"code": code, "message": message}}
    if details:
        payload["error"]["details"] = details
    response = jsonify(payload)
    response.status_code = status
    return response


def apply_security_headers(response: Response) -> Response:
    frontend_origin = current_app.config["FRONTEND_ORIGIN"]
    csp = (
        "default-src 'self'; "
        "base-uri 'self'; "
        "object-src 'none'; "
        "frame-ancestors 'none'; "
        "form-action 'self'; "
        "img-src 'self' data: blob:; "
        "script-src 'self' https://cdn.jsdelivr.net; "
        "style-src 'self'; "
        f"connect-src 'self' {frontend_origin}; "
        "media-src 'self' blob:;"
    )
    response.headers["Content-Security-Policy"] = csp
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(self), geolocation=(), microphone=()"
    response.headers["Cache-Control"] = "no-store"
    if request.is_secure or current_app.config.get("SESSION_COOKIE_SECURE"):
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains; preload"
        )
    return response


def apply_cors_headers(response: Response) -> Response:
    allowed_origin = current_app.config["FRONTEND_ORIGIN"]
    origin = request.headers.get("Origin")
    if origin == allowed_origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRF-Token"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    return response
