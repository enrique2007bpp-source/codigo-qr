# Deployment

Recommended production target:

```text
Vercel frontend -> Railway Flask backend -> Supabase database
```

For the full step-by-step guide, use `docs/VERCEL_RAILWAY_SUPABASE.md`.

## Backend

The backend can run on Railway, Render or Fly.io using `backend/Dockerfile`.

Required environment:

```text
APP_ENV=production
SECRET_KEY=<long-random-secret>
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=<argon2id-hash>
FRONTEND_ORIGIN=https://your-vercel-project.vercel.app
PUBLIC_FRONTEND_BASE_URL=https://your-vercel-project.vercel.app
SESSION_COOKIE_SECURE=true
SESSION_COOKIE_SAMESITE=None
LOG_DIR=/app/logs
```

For Supabase storage, add:

```text
STORAGE_BACKEND=supabase
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
SUPABASE_TABLE=equipment
```

For local JSON storage, mount persistent storage at `/app/data`, otherwise the JSON database will be lost on container replacement. When `STORAGE_BACKEND=supabase`, the equipment records live in Supabase and the Railway volume is optional.

## Frontend

Deploy the repository root to Vercel.

Before deployment, edit root `vercel.json` so `/api/*` points at the Railway backend URL.

`vercel.json` rewrites all direct equipment URLs, such as `/P108`, back to `frontend/index.html` so the SPA can load the record after login.

## Verification

1. Visit `/health` on the backend.
2. Log in from the Vercel frontend.
3. Create a test equipment record.
4. Open `https://misistema.com/<ID>` in a new private window and confirm login is required before the record loads.
5. Download the QR PNG and scan it with a phone camera.
