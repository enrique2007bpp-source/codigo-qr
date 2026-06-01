# Vercel + Railway + Supabase Deployment

Final architecture:

```text
Vercel
  static frontend
  /api/* rewrite
      ->
Railway
  Flask backend
      ->
Supabase
  equipment table with JSONB fields
```

## 1. Supabase

Create a Supabase project.

Open SQL Editor and run:

```text
backend/supabase_schema.sql
```

Copy:

- Project URL
- Service role key

The service role key is backend-only. Never add it to Vercel, frontend JavaScript or GitHub.

## 2. Railway Backend

Deploy this repository to Railway.

The repository root includes:

```text
Dockerfile
railway.toml
```

So Railway can deploy from the repository root. If Railway asks for a root directory, use:

```text
.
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
FRONTEND_ORIGIN=https://<your-vercel-project>.vercel.app
PUBLIC_FRONTEND_BASE_URL=https://<your-vercel-project>.vercel.app
SESSION_COOKIE_SECURE=true
SESSION_COOKIE_SAMESITE=None
SESSION_MINUTES=30
LOG_DIR=/app/logs
```

At first, if you do not have the Vercel URL yet, use a temporary value and update it later.

After Railway deploys, generate a public domain and test:

```text
https://<your-railway-backend>.up.railway.app/health
```

Expected:

```json
{"status":"healthy"}
```

## 3. Vercel Frontend

Before deploying to Vercel, edit root `vercel.json`.

Replace:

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
https://<your-vercel-project>.vercel.app/api/login
```

Vercel rewrites them to Railway.

Deploy to Vercel:

```text
Framework preset: Other
Build command: leave empty
Output directory: leave empty
Install command: leave empty
```

Because `vercel.json` maps files from `frontend/`, the repo can be deployed from the project root.

## 4. Final Railway URL Update

Once Vercel gives you the final production URL, update Railway:

```env
FRONTEND_ORIGIN=https://<your-vercel-project>.vercel.app
PUBLIC_FRONTEND_BASE_URL=https://<your-vercel-project>.vercel.app
```

Redeploy or restart the Railway backend.

## 5. Smoke Test

1. Open the Vercel URL.
2. Login with `admin` and the configured password.
3. Create equipment `P108`.
4. Open `/P108` directly.
5. Download the QR PNG.
6. Confirm the row appears in Supabase `public.equipment`.

## Important

Do not put these in Vercel:

```text
SUPABASE_SERVICE_ROLE_KEY
ADMIN_PASSWORD_HASH
SECRET_KEY
```

Vercel only serves the static frontend and rewrites `/api/*`. Railway owns all secrets.
