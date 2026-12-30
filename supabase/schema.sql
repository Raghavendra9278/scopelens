-- ScopeLens PostgreSQL Schema for Supabase (optional persistence layer)
-- Core analysis & editing workflow works WITHOUT login or Supabase enabled.

create table if not exists public.scopelens_briefs (
  id text primary key,
  project_name text not null,
  detected_category text not null check (
    detected_category in (
      'web_software',
      'ecommerce_payments',
      'booking_appointments',
      'business_service',
      'mobile_apps'
    )
  ),
  original_request text not null,
  readiness_score integer not null check (readiness_score >= 0 and readiness_score <= 100),
  analysis_mode text not null check (analysis_mode in ('gemini_live', 'demo_heuristic')),
  brief_json jsonb not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_scopelens_briefs_updated_at
  on public.scopelens_briefs (updated_at desc);

create index if not exists idx_scopelens_briefs_category
  on public.scopelens_briefs (detected_category);

-- Note: For Round 2 public judge access without login, backend writes use
-- SUPABASE_SERVICE_ROLE_KEY strictly server-side (never exposed in browser).
-- Enable RLS if exposing read-only share links directly from the browser in Round 3.
alter table public.scopelens_briefs enable row level security;
