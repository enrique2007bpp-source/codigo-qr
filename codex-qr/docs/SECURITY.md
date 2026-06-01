# Security Notes

This is a single-admin system. There is no role model, registration flow or public equipment endpoint.

Implemented controls:

- Argon2id password verification through `ADMIN_PASSWORD_HASH`.
- Flask signed server-side session cookie configured as `HttpOnly`, `Secure` in production and `SameSite=None` for cross-site frontend/API deployment.
- CSRF token required on all mutating requests.
- Login throttling plus route-level sliding-window rate limits.
- Strict ID validation and dynamic field validation.
- Auth checks on equipment reads, writes and QR downloads.
- Generic equipment 404 responses to reduce enumeration feedback.
- CSP, HSTS, frame denial, no-sniff, referrer and permissions headers.
- Strict CORS allowlist with credentials only for `FRONTEND_ORIGIN`.
- Locked JSON writes with atomic replacement and rolling backups.
- Optional Supabase JSONB storage with service-role access confined to the backend.
- Structured audit logging for authentication, CRUD, QR and exception events.

Operational hardening:

- Store `SECRET_KEY` and `ADMIN_PASSWORD_HASH` in the deployment platform secret manager.
- Store `SUPABASE_SERVICE_ROLE_KEY` only in Railway/backend secrets. Never place it in Vercel or JavaScript.
- Serve both frontend and API over HTTPS.
- Prefer a same-site reverse proxy for `/api/*` when possible.
- Add Redis-backed rate limiting before scaling to many API instances.
- Run dependency scanning and SAST in CI before deployment.
