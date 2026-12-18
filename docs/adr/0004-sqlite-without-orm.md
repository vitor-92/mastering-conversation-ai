# 0004. SQLite with plain SQL migrations, no ORM

- Status: accepted
- Date: 2026-12-17

## Context

The app is single-user and local. Data is small: sessions, messages, corrections and review cards. Installation must be zero-setup for someone cloning the repo. The persistence boundary is already isolated behind the `Repository` port.

## Decision

We will use SQLite through the standard-library `sqlite3` module, with numbered `.sql` migration files applied at startup and tracked in a `schema_migrations` table. Rich domain objects (corrections, summaries, card state) are stored as validated JSON, and the fields we query or aggregate on get real columns (`due_at`, `correction_issues.category`). One connection in WAL mode, guarded by a lock.

## Consequences

- Zero setup: the database is a file in `data/`. Backups are a file copy.
- The SQL is visible and reviewable; no hidden queries.
- No dependency on an ORM or a migration tool.
- Repository methods are written by hand (about 200 lines). Acceptable at this size. If the schema grows past ~10 tables or needs complex relations, revisit this.
- Sync I/O inside async routes: SQLite calls on a local file take microseconds, and FastAPI runs sync routes in a threadpool.

## Alternatives considered

- **SQLAlchemy + Alembic**: industry standard, but a heavy dependency and ceremony for four tables with no relational queries beyond a join.
- **PostgreSQL**: the learner would have to run a database server. Wrong for a local-first desktop-style app.
- **JSON files**: no atomic writes, no aggregate queries for progress.
