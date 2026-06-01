import os
import secrets
from dataclasses import dataclass
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AppConfig:
    env: str
    storage_backend: str
    secret_key: str
    admin_username: str
    admin_password_hash: str
    data_path: Path
    backup_dir: Path
    audit_log_path: Path
    supabase_url: str
    supabase_service_role_key: str
    supabase_table: str
    frontend_origin: str
    public_frontend_base_url: str
    session_cookie_secure: bool
    session_cookie_samesite: str
    session_minutes: int
    max_json_bytes: int


def load_config() -> AppConfig:
    env = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "development")).lower()
    is_production = env == "production"

    secret_key = os.getenv("SECRET_KEY")
    if not secret_key:
        if is_production:
            raise RuntimeError("SECRET_KEY is required in production")
        secret_key = secrets.token_urlsafe(48)

    admin_password_hash = os.getenv("ADMIN_PASSWORD_HASH", "")
    if not admin_password_hash:
        raise RuntimeError(
            "ADMIN_PASSWORD_HASH is required. Generate it with "
            "`python backend/scripts/create_admin_hash.py`."
        )

    data_dir = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
    log_dir = Path(os.getenv("LOG_DIR", Path(__file__).resolve().parents[1] / "logs"))

    return AppConfig(
        env=env,
        storage_backend=os.getenv("STORAGE_BACKEND", "json").strip().lower(),
        secret_key=secret_key,
        admin_username=os.getenv("ADMIN_USERNAME", "admin"),
        admin_password_hash=admin_password_hash,
        data_path=Path(os.getenv("DATA_PATH", data_dir / "equipment.json")),
        backup_dir=Path(os.getenv("BACKUP_DIR", data_dir / "backups")),
        audit_log_path=Path(os.getenv("AUDIT_LOG_PATH", log_dir / "audit.log")),
        supabase_url=os.getenv("SUPABASE_URL", ""),
        supabase_service_role_key=os.getenv("SUPABASE_SERVICE_ROLE_KEY", ""),
        supabase_table=os.getenv("SUPABASE_TABLE", "equipment"),
        frontend_origin=os.getenv("FRONTEND_ORIGIN", "http://localhost:8080"),
        public_frontend_base_url=os.getenv(
            "PUBLIC_FRONTEND_BASE_URL", "https://misistema.com"
        ).rstrip("/"),
        session_cookie_secure=_env_bool("SESSION_COOKIE_SECURE", is_production),
        session_cookie_samesite=os.getenv(
            "SESSION_COOKIE_SAMESITE", "None" if is_production else "Lax"
        ),
        session_minutes=int(os.getenv("SESSION_MINUTES", "30")),
        max_json_bytes=int(os.getenv("MAX_JSON_BYTES", "32768")),
    )
