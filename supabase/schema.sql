-- Swarm kit: event store for the Swarm Inspector (run once in the Supabase SQL editor).
create extension if not exists pgcrypto with schema extensions;

create table if not exists public.swarm_events (
  uid     text primary key,
  ts      timestamptz not null,
  project text not null,
  src     text not null,
  dst     text not null,
  sev     text not null check (sev in ('info','ok','warn','crit')),
  msg     text not null default '',
  wo      text not null default 'None',
  stage   smallint not null default 0,
  tok     integer not null default 0,
  agent   text,
  detail  text
);
create index if not exists swarm_events_project_ts on public.swarm_events (project, ts desc);
create index if not exists swarm_events_wo on public.swarm_events (wo) where wo <> 'None';
alter table public.swarm_events enable row level security;
-- No policies on purpose: the table can't be read or written with the public keys.

create schema if not exists private;
revoke all on schema private from public, anon, authenticated;
create table if not exists private.config (k text primary key, v text not null);
insert into private.config values ('ingest_key', encode(extensions.gen_random_bytes(24), 'hex'))
on conflict (k) do nothing;

create or replace function public.swarm_ingest(p_key text, p_rows jsonb)
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare n integer;
begin
  if p_key is null or p_key <> (select v from private.config where k = 'ingest_key') then
    raise exception 'bad key' using errcode = '28000';
  end if;
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 500 then
    raise exception 'rows must be an array of at most 500';
  end if;
  insert into public.swarm_events (uid, ts, project, src, dst, sev, msg, wo, stage, tok, agent, detail)
  select r->>'uid', (r->>'ts')::timestamptz, left(r->>'project', 80), left(r->>'from', 20), left(r->>'to', 20),
         coalesce(nullif(r->>'sev',''),'info'), left(coalesce(r->>'msg',''), 300), left(coalesce(r->>'wo','None'), 40),
         coalesce((r->>'stage')::smallint, 0), greatest(0, coalesce((r->>'tok')::integer, 0)),
         left(r->>'agent', 60), left(r->>'detail', 1500)
  from jsonb_array_elements(p_rows) r
  on conflict (uid) do nothing;
  get diagnostics n = row_count;
  return n;
end $$;

revoke all on function public.swarm_ingest(text, jsonb) from public, authenticated;
grant execute on function public.swarm_ingest(text, jsonb) to anon;
comment on function public.swarm_ingest(text, jsonb) is 'Key-gated ingest for Claude Code swarm hooks. anon EXECUTE is intentional; calls without the private ingest key are rejected.';

-- Your ingest key (put it in swarm.env as SWARM_INGEST_KEY):
-- select v from private.config where k = 'ingest_key';
