# Project 011 — Task Management REST API

## Evidence status

**Local application verification: PASS.** Publication, matching CI and consolidated
portfolio/index synchronization will be recorded after their actual verification.
Personal documentation review, walkthrough and independent change remain pending.

83 tests passed; statement coverage 95.55% and branch
coverage 85.87% (93.83% combined).
Ruff lint/format, dependency consistency, audit (zero known findings across
53 dependencies), source/wheel builds and clean installed-wheel
loopback HTTP verification passed. See [verification.md](verification.md) and the
[actual synthetic transcript](demo.txt). The local verification also includes a
regression for SQLite journal disappearance during a concurrent commit; a single
metadata snapshot avoids a false storage failure without changing the schema or API.

## Implemented behavior

The API provides health, task creation, filtered and paginated listing, individual
lookup, partial updates and deletion. Task fields include stable IDs, trimmed
titles, priority, completion state and UTC creation/completion timestamps.
Repeated completion preserves its original timestamp; reopening clears it.

The design separates FastAPI routes, Pydantic contracts, task rules and SQLite
connection/transaction handling. Configuration requires an explicit database
path. Database initialization is separate from serving and refuses to adopt
existing files. SQL values use bound parameters, and related updates share a
transaction. The provided launcher binds only to `127.0.0.1`.

Input and pagination limits, strict body booleans, unexpected-field rejection,
server-owned timestamps and sanitized errors define the HTTP boundary. SQLite
constraints protect stored invariants. The injected UTC clock supports
deterministic transition tests.

## Limitations

This is a local educational service with synthetic data. It has no authentication,
multi-user isolation, public backend deployment, distributed storage, total
database-size quota, backup workflow or automatic migrations. SQLite allows one
writer at a time. Filesystem checks address accidental misuse by a trusted local
operator, not hostile concurrent file replacement.

The reserved `due_date` and overdue-filter challenge remains unimplemented.

## Learning and documentation

- Architecture: [architecture.md](architecture.md)
- Personal walkthrough and exercises: [learning-guide.md](learning-guide.md)
- Actual checks: [verification.md](verification.md)
- Actual synthetic HTTP output: [demo.txt](demo.txt)

Documentation review, personal code walkthrough and independent change all remain
**pending**. Engineering release evidence must not be interpreted as personal
mastery or curriculum completion.

## Résumé evidence draft

Candidate wording, to use only after the associated verification passes:

> Built a local FastAPI task-management service with validated CRUD endpoints,
> transactional SQLite persistence, deterministic pagination and UTC completion
> rules; verified its API behavior and installation through automated tests and
> an installed loopback smoke check.

Add only measured test/coverage figures and confirmed release links. Do not imply
production traffic, public hosting, users, performance benchmarks or completed
personal study.

## Remaining release work

Run and record the full quality checks; publish the authorized repository; verify
the exact published commit's CI; capture the installed synthetic demonstration;
then verify the portfolio deployment and index synchronization. Root release
coordination will replace this section with observed final evidence or any actual
remaining blocker.
