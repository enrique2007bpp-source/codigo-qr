# Netlify + Railway + Supabase Deployment

This is an alternative deployment path. The current recommended path for this project is `docs/VERCEL_RAILWAY_SUPABASE.md`.

Final architecture:

```text
Netlify
  static frontend
  /api/* proxy
      ->
Railway
  Flask backend
      ->
Supabase
  equipment table with JSONB fields
```

## 1. Supabase

Create a Supabase project.

Open SQL Editor and run `backend/supabase_schema.sql`.

Copy these values from Supabase:

- Project URL
- Service role key

The service role key is a backend secret. Never add it to Netlify, frontend JavaScript or GitHub.

## 2. Railway Backend

Deploy the repository to Railway.

The project now includes a root `Dockerfile` and root `railway.toml`, so Railway can deploy from the repository root. You do not need to find the Root Directory setting.

If Railway asks for a root directory anyway, you can choose either:

```text
Root directory: .
```

or:

```text
Root directory: backend
```

From the repository root, Railway will use:

```text
Dockerfile
railway.toml
```

From `backend`, Railway will use:

```text
backend/Dockerfile
backend/railway.toml
```

Add these Railway variables:

```env
APP_ENV=production
STORAGE_BACKEND=supabase
SECRET_KEY=<long-random-secret>
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=<argon2id-hash-for-IES.GSR.2026>
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
SUPABASE_TABLE=equipment
FRONTEND_ORIGIN=https://<your-netlify-site>.netlify.app
PUBLIC_FRONTEND_BASE_URL=https://<your-netlify-site>.netlify.app
SESSION_COOKIE_SECURE=true
SESSION_COOKIE_SAMESITE=None
SESSION_MINUTES=30
LOG_DIR=/app/logs
```

With Supabase, no Railway volume is required for inventory records.

After deploy, test:

```text
https://<your-railway-backend>.up.railway.app/health
```

Expected:

```json
{"status":"healthy"}
```

## 3. Netlify Frontend

Deploy the same repository to Netlify using:

```text
Base directory: frontend
Build command: leave empty
Publish directory: .
```

Before deploying, edit `frontend/netlify.toml` and replace:

```text
https://your-railway-backend.up.railway.app
```

with the real Railway backend URL.

The frontend config is already prepared:

```js
window.INVENTORY_CONFIG = {
  apiBaseUrl: "",
  publicBaseUrl: window.location.origin
};
```

That means browser requests go to:

```text
https://<your-netlify-site>.netlify.app/api/login
```

Netlify proxies them to Railway.

## 4. Final Railway URL Update

Once Netlify gives you the final URL, update Railway:

```env
FRONTEND_ORIGIN=https://<your-netlify-site>.netlify.app
PUBLIC_FRONTEND_BASE_URL=https://<your-netlify-site>.netlify.app
```

Redeploy/restart the Railway backend.

## 5. Smoke Test

1. Open the Netlify URL.
2. Login with `admin` and the configured password.
3. Create equipment `P108`.
4. Open `/P108` directly.
5. Download the QR PNG.
6. Confirm the row appears in Supabase `public.equipment`.

## Important

Do not put these in Netlify:

```text
SUPABASE_SERVICE_ROLE_KEY
ADMIN_PASSWORD_HASH
SECRET_KEY
```

Netlify only needs static frontend files. Railway owns all secrets.
