"""The tables, and how to open them."""

import sqlite3
from pathlib import Path

TABLES = """
create table if not exists builds (
  id integer primary key, package text not null, commit_id text not null,
  store_path text not null, built_at real not null,
  unique (package, commit_id));
create table if not exists targets (
  id integer primary key, build_id integer not null references builds,
  key text not null, fuzzer text not null, location text not null,
  sequence integer not null, map_size integer not null,
  unique (build_id, key));
create table if not exists leases (
  id integer primary key, target_id integer not null references targets,
  variant text not null, cpu integer not null, unit text not null unique,
  manager text not null, started_at real not null,
  state text not null check (state in ('starting','running','ending','ended','failed')),
  ended_at real, reason text,
  first_execs integer, first_edges integer, execs integer, edges integer,
  progress_at real, cpu_seconds real not null default 0);
create unique index if not exists one_fuzzer_per_core on leases (cpu)
  where state in ('starting','running','ending');
create unique index if not exists one_lease_per_campaign on leases (target_id, variant)
  where state in ('starting','running','ending');
create table if not exists samples (
  lease_id integer not null references leases, at real not null,
  execs integer not null, edges integer not null, corpus integer not null,
  crashes integer not null, hangs integer not null, stability real not null);
create table if not exists crash_groups (
  id integer primary key, key text not null, kind text not null, error text not null,
  functions text not null, unique (key, kind, error, functions));
create table if not exists crashes (
  id integer primary key, target_id integer not null references targets, digest text not null,
  path text not null, found_at real not null, size integer not null,
  group_id integer references crash_groups,
  unique (target_id, digest));
create table if not exists jobs (
  id integer primary key, kind text not null, package text not null, subject text not null,
  goal text not null, evidence text not null, added_at real not null,
  state text not null check (state in ('waiting','running','done','shelved')));
create unique index if not exists one_open_job_per_subject on jobs (kind, package, subject)
  where state in ('waiting','running');
create table if not exists attempts (
  id integer primary key, job_id integer not null references jobs, started_at real not null,
  ended_at real, outcome text check (outcome in ('succeeded','failed','interrupted')),
  reason text, commit_id text);
create unique index if not exists one_attempt_at_a_time on attempts (job_id) where ended_at is null;
create table if not exists reopenings (
  id integer primary key, job_id integer not null references jobs, attempt_id integer not null, at real not null,
  reason text not null);
create table if not exists requests (
  job_id integer primary key references jobs);
create table if not exists withdrawals (
  id integer primary key, job_id integer not null references jobs, at real not null, reason text not null);
create table if not exists chat (
  id integer primary key, at real not null, who text not null check (who in ('person','planner','error')),
  text text not null, upto integer);
create table if not exists sessions (
  id integer primary key, attempt_id integer references attempts, role text not null,
  started_at real not null, ended_at real, outcome text, detail text,
  cost_usd real not null default 0);
create table if not exists facts (
  id integer primary key, package text not null, commit_id text not null, text text not null,
  command text not null, at real not null);
create table if not exists ideas (
  id integer primary key, package text not null, commit_id text not null, subject text not null,
  goal text not null, evidence text not null, at real not null, job_id integer references jobs);
create table if not exists findings (
  id integer primary key, package text not null, job_id integer not null references jobs, commit_id text not null,
  group_id integer, verdict text not null check (verdict in ('harness','library','known')),
  title text not null, text text not null, at real not null);
create table if not exists merges (
  id integer primary key, attempt_id integer not null references attempts, commit_id text not null, base text not null,
  packages text not null, at real not null, ended_at real, reason text,
  state text not null check (state in ('probation','kept','reverted','stuck')));
create table if not exists budget_resets (
  id integer primary key, at real not null, budget text not null);
create table if not exists summaries (
  id integer primary key, at real not null, health text not null check (health in ('good','warning','bad')),
  headline text not null, text text not null);
create table if not exists events (
  id integer primary key, at real not null, kind text not null, payload text not null);
"""


def open_store(state: Path) -> sqlite3.Connection:
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    conn = sqlite3.connect(state / "warden.db", timeout=30, autocommit=True)
    conn.row_factory = sqlite3.Row
    conn.execute("pragma journal_mode = wal")
    conn.execute("pragma foreign_keys = on")
    conn.executescript(TABLES)
    return conn
