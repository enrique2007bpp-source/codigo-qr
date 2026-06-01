# Supabase Setup

Supabase replaces the local JSON file in production. The frontend still talks only to Flask; Supabase keys must never be placed in Vercel or frontend JavaScript.

## 1. Create Project

Create a Supabase project and copy:

- Project URL: `https://<project-ref>.supabase.co`
- Service role key: server-only secret

Use the service role key only in Railway backend variables.

## 2. Create Table

Open Supabase SQL Editor and run:

```sql
create table if not exists public.equipment (
  id text primary key,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  qr_url text not null,
  fields jsonb not null default '{}'::jsonb,
  constraint equipment_id_format check (id ~ '^[A-Z0-9][A-Z0-9_-]{1,31}$'),
  constraint equipment_fields_is_object check (jsonb_typeof(fields) = 'object')
);

create index if not exists equipment_fields_gin_idx
  on public.equipment using gin (fields);

alter table public.equipment enable row level security;

revoke all on public.equipment from anon;
revoke all on public.equipment from authenticated;
```

The same SQL is stored in `backend/supabase_schema.sql`.

## 3. Railway Variables

Add these in Railway, not in GitHub:

```env
STORAGE_BACKEND=supabase
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
SUPABASE_TABLE=equipment
```

Keep the existing backend variables too:

```env
APP_ENV=production
SECRET_KEY=<long-random-secret>
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=<argon2id-hash>
FRONTEND_ORIGIN=https://<your-vercel-project>.vercel.app
PUBLIC_FRONTEND_BASE_URL=https://<your-vercel-project>.vercel.app
SESSION_COOKIE_SECURE=true
SESSION_COOKIE_SAMESITE=None
LOG_DIR=/app/logs
```

With Supabase, `DATA_DIR` and a Railway volume are no longer required for equipment records.

## 4. Vercel

Vercel does not need Supabase variables. Keep:

```js
window.INVENTORY_CONFIG = {
  apiBaseUrl: "",
  publicBaseUrl: window.location.origin
};
```

Rewrite `/api/*` in root `vercel.json` to Railway.

## 5. Security Notes

- Do not expose `SUPABASE_SERVICE_ROLE_KEY` in frontend code.
- Do not use Supabase Auth for this app unless you intentionally redesign authentication.
- RLS is enabled and anonymous/authenticated roles are revoked; Flask backend access uses the service role key.
- The Flask session, CSRF and rate limiting remain the primary access controls.
