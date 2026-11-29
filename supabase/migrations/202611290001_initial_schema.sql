-- Facebook Groups Market Collector
-- Apply this migration in Supabase SQL Editor.
-- The service-role key is for server-side collector use only. Never expose it to browsers.
create extension if not exists pgcrypto;

create table if not exists public.groups (
  id uuid primary key default gen_random_uuid(),
  platform text not null default 'facebook',
  group_url text not null unique,
  external_group_id text,
  name text,
  is_active boolean not null default true,
  poll_interval_minutes integer not null default 30 check (poll_interval_minutes between 5 and 10080),
  last_cursor text,
  last_attempt_at timestamptz,
  last_success_at timestamptz,
  last_status text not null default 'pending' check (last_status in ('pending','ok','error','paused')),
  last_error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.posts (
  id uuid primary key default gen_random_uuid(),
  platform text not null default 'facebook',
  source_group_id uuid not null references public.groups(id) on delete cascade,
  external_post_id text not null,
  post_url text,
  message text,
  author_name text,
  author_id text,
  published_at timestamptz,
  media jsonb not null default '[]'::jsonb,
  reaction_count integer,
  comment_count integer,
  is_published boolean not null default true,
  raw_data jsonb not null default '{}'::jsonb,
  first_seen_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(platform, source_group_id, external_post_id)
);
create index if not exists posts_published_at_idx on public.posts (published_at desc);
create index if not exists posts_source_group_idx on public.posts (source_group_id);
create index if not exists posts_published_visible_idx on public.posts (published_at desc) where is_published = true;

create table if not exists public.collection_runs (
  id uuid primary key default gen_random_uuid(),
  source_group_id uuid references public.groups(id) on delete set null,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  status text not null default 'running' check (status in ('running','ok','error','paused')),
  pages_fetched integer not null default 0,
  posts_received integer not null default 0,
  posts_inserted integer not null default 0,
  error_message text
);
create index if not exists collection_runs_started_at_idx on public.collection_runs (started_at desc);

alter table public.groups enable row level security;
alter table public.posts enable row level security;
alter table public.collection_runs enable row level security;

drop policy if exists "Public can read published posts" on public.posts;
create policy "Public can read published posts"
  on public.posts for select to anon, authenticated
  using (is_published = true);

-- No anon/authenticated write policies are intentionally created.
-- Collector writes use SUPABASE_SERVICE_ROLE_KEY only in a trusted backend.

insert into public.groups (group_url) values
  ('https://www.facebook.com/share/g/1ABa5FN72n/'),
  ('https://www.facebook.com/share/g/1FUMFpR4sg/'),
  ('https://www.facebook.com/share/g/19GH5UKxRR/'),
  ('https://www.facebook.com/share/g/1EEA43Vtb7/'),
  ('https://www.facebook.com/share/g/1CJnMi9QBg/'),
  ('https://www.facebook.com/share/g/1Sr6fP883i/')
on conflict (group_url) do nothing;
