# Secure IT Equipment Inventory

Production-oriented single-admin inventory system for school/lab computers.

The intended production deployment is now:

```text
Vercel frontend -> Railway Flask API -> Supabase JSONB storage
```

See `docs/VERCEL_RAILWAY_SUPABASE.md` for the exact deployment sequence.

## Architecture

The system is split into a Vercel-compatible static frontend and an external Flask API.

- `frontend/`: HTML, CSS and vanilla JavaScript SPA. Vercel rewrites `/{ID}` to `index.html`, then the app extracts the ID and calls the API.
- `backend/`: Flask REST API with session authentication, CSRF protection, secure headers, audit logging, QR generation and JSON/Supabase document storage.
- `backend/data/equipment.json`: local document database shaped as `{ "equipment": { "P108": { ...record } } }`.
- Supabase production storage: `public.equipment.fields` stores dynamic equipment data as `jsonb`.
- `backend/data/backups/`: rolling JSON backups created before each mutation.

Reusable patterns from the provided archives were applied: semantic REST envelopes, repository-style storage isolation, edge validation, rate limiting, audit events, OWASP controls, mobile-first layout and deployment health checks.

## Folder Structure

```text
backend/
  inventory_app/
    app.py              Flask routes and API wiring
    audit.py            JSON audit log events
    config.py           environment-based configuration
    qr.py               server-side PNG QR generation
    security.py         sessions, CSRF, throttling, secure headers
    storage.py          locked JSON document store with atomic writes
    supabase_storage.py Supabase JSONB document store
    validation.py       ID and dynamic field validation
  supabase_schema.sql   Supabase table and security setup
  scripts/create_admin_hash.py
  tests/test_api.py
  Dockerfile
  railway.toml
frontend/
  assets/css/styles.css
  assets/js/api.js
  assets/js/app.js
  assets/js/config.js
  index.html
vercel.json
docs/
```

## Data Model

```json
{
  "id": "P108",
  "created_at": "2026-05-29T10:00:00+00:00",
  "updated_at": "2026-05-29T10:00:00+00:00",
  "qr_url": "https://misistema.com/P108",
  "fields": {
    "RAM": "16GB DDR5",
    "CPU": "Intel i5-12400",
    "Disk": "512GB SSD"
  }
}
```

`fields` is intentionally dynamic. Field names are validated to block control characters, `$` prefixes and dot notation.

## Backend Setup

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python scripts/create_admin_hash.py
```

Create environment variables from `backend/.env.example`. Set `ADMIN_PASSWORD_HASH` to the generated Argon2id hash for the required admin password, and set a long random `SECRET_KEY`.

For Supabase production storage, set:

```env
STORAGE_BACKEND=supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
SUPABASE_TABLE=equipment
```

Run `backend/supabase_schema.sql` in the Supabase SQL editor before starting the API.

Run locally:

```bash
flask --app wsgi run --host 127.0.0.1 --port 5000
```

## Frontend Setup

The frontend is configured to call same-origin `/api/*` so Vercel can rewrite API traffic to Railway:

```js
window.INVENTORY_CONFIG = {
  apiBaseUrl: "",
  publicBaseUrl: window.location.origin
};
```

Deploy the repository root to Vercel. Root `vercel.json` rewrites direct URLs such as `/P108` to the SPA and `/api/*` to Railway.

## API

All equipment routes require an authenticated session. Mutating routes also require `X-CSRF-Token`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/login` | Start admin session |
| `POST` | `/api/logout` | End session |
| `GET` | `/api/session` | Check session and get CSRF token |
| `GET` | `/api/equipment?q=P108` | Search records |
| `GET` | `/api/equipment/<id>` | Read one record |
| `POST` | `/api/equipment` | Create record |
| `PUT` | `/api/equipment/<id>` | Replace dynamic fields |
| `DELETE` | `/api/equipment/<id>` | Delete record |
| `GET` | `/api/equipment/<id>/qr` | Return PNG QR |

Errors use:

```json
{ "error": { "code": "validation_error", "message": "Request validation failed" } }
```

## QR Flow

On create, the backend stores `qr_url = PUBLIC_FRONTEND_BASE_URL/{ID}`. The frontend previews the QR with `qrcodejs`; `/api/equipment/<id>/qr` provides an authenticated PNG download.

The scanner page uses `html5-qrcode`, extracts either a full URL path or plain ID, and routes to `/{ID}`.

## Security Controls

- Single admin only: no role or multi-user model.
- Argon2id password hash via `ADMIN_PASSWORD_HASH`; no plaintext password in source.
- Server-side sessions with `HttpOnly`, `Secure` and `SameSite` configurable cookies.
- CSRF token required on `POST`, `PUT` and `DELETE`.
- Login throttling and sliding-window API rate limits.
- Strict ID and dynamic field validation.
- Generic 404 for missing or malformed equipment IDs to reduce enumeration signals.
- Auth required for direct URL lookups and QR PNGs to prevent IDOR.
- CSP, HSTS, frame denial, no-sniff, referrer and permissions headers.
- Strict CORS allowlist through `FRONTEND_ORIGIN`.
- Atomic JSON writes, file locking and rolling backups.
- JSON audit logs for login, logout, CRUD, search, QR and exceptions.

## STRIDE Threat Model

| Threat | Risk | Mitigation |
| --- | --- | --- |
| Spoofing | Stolen or guessed admin credentials | Argon2id hash, secure cookies, login throttling, short sessions |
| Tampering | Corrupt or malicious JSON updates | validation before persistence, file lock, atomic replace, backups |
| Repudiation | Admin action cannot be traced | append-only rotating audit log with action, path, IP and outcome |
| Information disclosure | Unauthorized equipment access | session enforcement on all equipment and QR endpoints, CORS allowlist |
| Denial of service | Login/API flooding | route-scoped rate limits, max body size, bounded field counts |
| Elevation of privilege | Role bypass or IDOR | no role system, single admin session check, no public equipment reads |

## OWASP Mapping

| OWASP Top 10 | Coverage |
| --- | --- |
| A01 Broken Access Control | Auth decorators on equipment routes, generic 404, no anonymous QR |
| A02 Cryptographic Failures | Argon2id password hashing, secure session cookies, HTTPS/HSTS ready |
| A03 Injection | Strict JSON validation, no SQL, no dynamic eval, unsafe field-name rejection |
| A04 Insecure Design | STRIDE model, single-admin trust boundary, CSRF and rate-limit design |
| A05 Misconfiguration | Environment config, CSP/CORS headers, production secret checks |
| A06 Vulnerable Components | Pinned backend dependencies, CI dependency scan recommended |
| A07 Auth Failures | Login throttling, session expiration, HttpOnly cookies |
| A08 Data Integrity Failures | Atomic writes, backups, validation before persistence |
| A09 Logging Failures | Structured audit log and exception events |
| A10 SSRF | No outbound URL fetches from user input |

## Deployment

Backend options:

- Railway/Render/Fly.io with `backend/Dockerfile`.
- For the recommended Railway + Supabase setup, set `STORAGE_BACKEND=supabase` and the Supabase variables. No Railway volume is required for equipment records.
- For local JSON storage, mount persistent storage at `/app/data` for `equipment.json`.
- Set `FRONTEND_ORIGIN`, `PUBLIC_FRONTEND_BASE_URL`, `SECRET_KEY`, `ADMIN_PASSWORD_HASH`, `SESSION_COOKIE_SECURE=true`, `SESSION_COOKIE_SAMESITE=None`.

Vercel:

- Deploy from the repository root.
- Keep `vercel.json` in the repository root.
- Replace the Railway placeholder in `vercel.json` before production deploy.

For cross-site cookies, production must use HTTPS and `SameSite=None; Secure`. A same-site reverse proxy is even cleaner, for example `https://misistema.com/api/*` forwarding to Flask.

## DevSecOps

Recommended CI stages:

1. Install backend dependencies from `requirements.txt`.
2. Run `pytest`.
3. Run dependency scanning with `pip-audit` or equivalent.
4. Run SAST with Bandit/Semgrep.
5. Run DAST smoke checks against a staging deployment.
6. Publish frontend to Vercel and backend container only after tests pass.

Secrets belong in platform secret stores, never in Git. Rotate `SECRET_KEY` and the admin password after staff changes.

The starter workflow in `.github/workflows/security-ci.yml` runs tests, dependency scanning and a Bandit static security scan.

## Logging, Monitoring and Recovery

- Audit log: `backend/logs/audit.log`, rotating at 1 MB with 10 retained files.
- Monitor: failed logins, 429 spikes, 5xx errors, missing backup creation and disk usage.
- Backups: every mutation copies the current JSON database to `data/backups`, retaining the latest 25.
- Recovery: stop the API, copy a known-good backup over `equipment.json`, restart, then verify `/health` and a sample record.

## Testing

Backend tests are in `backend/tests/test_api.py` and cover authentication, CRUD and validation.

```bash
cd backend
pytest
```

Add browser tests for Vercel routing, login, create/edit/delete, QR download and scanner fallback before production rollout.
