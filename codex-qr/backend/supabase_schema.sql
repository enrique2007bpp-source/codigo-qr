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
