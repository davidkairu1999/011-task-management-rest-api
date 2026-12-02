# Project 011/100 — Task Management REST API

**Result: PASS. Curriculum status: Implemented. Personal learning: pending.**

This report records verified application publication and the consolidated 011–020 portfolio/index integration. It does not claim personal mastery or completion. Local verification: 2026-12-02 (recorded date; precise timestamp not recorded). Live portfolio verification: 2026-12-02T08:04:35.912Z.

## Repository and verified application release

- Public repository: [011-task-management-rest-api](https://github.com/davidkairu1999/011-task-management-rest-api). Owner: `davidkairu1999`; default branch: `main`.
- Application release SHA: `9b21d05bed564672eae6699d88af93c346eca326`.
- Matching successful application CI: [run 46824809716](https://github.com/davidkairu1999/011-task-management-rest-api/actions/runs/46824809716).
- Published file hashes matched the local release tree; the release working tree was clean and synchronized.

This report is an evidence-only follow-up to that tested application release. The consolidated batch handoff records the final report commit and its matching CI after publication.

## Implemented endpoints and features

- GET /health and generated /openapi.json plus /docs.
- POST/GET /tasks and GET/PATCH/DELETE /tasks/{id}; stable IDs, strict titles/priorities/booleans, created/completed timestamps and 201/204/404 responses.
- Combined completed/priority filters, limit1–100 and offset0–10000, ascending ID order and matching total counts.
- Repeated completion preserves its timestamp; reopening clears it; persistence survives application recreation.

## Architecture, data design and safety

Thin FastAPI routes use bounded Pydantic contracts and a TaskService with parameterized SQL. An explicit owned SQLite database supplies operation-scoped connections, read snapshots and BEGIN IMMEDIATE writes; a shared HTTP boundary limits bodies and sanitizes errors.

- Separate exclusive database initialization from serving; use per-project application/schema markers, owner-only files and safe path checks.
- Open and close each SQLite connection within one synchronous operation; enable foreign keys and bound busy waits; serialize related writes with BEGIN IMMEDIATE.
- Bind the launcher to127.0.0.1, cap bodies at16KiB, sanitize validation/storage errors and expose no public backend demo.

## Engineering challenges

- Keeping a repeated completion request idempotent while allowing reopening and later completion.
- Preventing accidental adoption of an unrelated SQLite file, including unexpected schema triggers or views.
- Making Ruff first-party package classification stable in a clean CI checkout after an initial lint-only CI failure.

## Actual verification

| Check | Actual result |
|---|---|
| Python / packaging | Python 3.12; independent src package; console and module entry points |
| Automated tests | 83 passed |
| Statement coverage | 408/427 = 95.55% |
| Branch coverage | 79/92 = 85.87% |
| Combined coverage | 93.83% |
| Ruff lint and formatting | Passed |
| Dependency consistency | Passed |
| Pinned dependency audit | Zero known findings across 53 dependencies at execution time |
| Source distribution and wheel | Built successfully |
| Clean installed wheel outside checkout | Passed; isolated import and both entry points |
| Installed loopback HTTP demonstration | Passed, including expected negative outcomes |



Actual installed-wheel loopback HTTP transcript: health, creation, combined filters, completion, repeated completion, reopening, invalid-title422, deletion204 and missing-task404. Only synthetic tasks were used.

The [actual HTTP transcript](demo.txt) and [rendered demonstration](demo.png) use synthetic fixtures. Tests use only in-process or owned loopback services. Coverage measures in-process paths; installed subprocess checks are recorded separately. Dependency auditing is time-specific and does not guarantee future vulnerability absence. See [verification.md](verification.md) for reproducible evidence and observed dependency warnings.

## Shared publication evidence

- Portfolio commit: `d1c5e692689a43611433dc12d4ea55333dbfb836`.
- Successful validation/deployment: [run 46837738101](https://github.com/davidkairu1999/davidkairu1999.github.io/actions/runs/46837738101).
- Local checks: npm ci, lint, TypeScript, 73 unit/component tests, production build and 20 browser/accessibility tests passed.
- [Live portfolio](https://davidkairu1999.github.io/#project100): all ten new records rendered Implemented with their verified source links and matching demonstration-image hashes. No browser errors or external browser requests were observed.
- Master index commit: `7d666495f7c0a36f7cf656879f1cf01423058bc4`. [Published index](https://github.com/davidkairu1999/project100-index): remote README bytes matched the local file.
- Curriculum totals: **20 Implemented / 100; 0 Completed / 100**. Project 000 is excluded.
- Original 100 IDs, titles, levels and ordering were preserved, along with earlier progress records and learning flags. Projects 001–010, ancestor/profile repositories, global Git/authentication configuration and unrelated projects were not modified by this batch.

## Learning artifacts and reserved independent practice

Read [architecture.md](architecture.md), [learning-guide.md](learning-guide.md), [verification.md](verification.md) and [demo.txt](demo.txt). The guide contains concepts, source-reading order, prediction/debugging exercises and interview questions.

Reserved challenge: **Add due_date and overdue-task filtering with focused tests and a documented schema upgrade.** This feature is deliberately unimplemented.

Documentation review, personal code walkthrough and independently implemented change remain **pending**; corresponding portfolio flags remain false.

## Draft résumé evidence

Built a local FastAPI task API with transactional SQLite persistence, combined filters and UTC completion rules; verified 83 automated tests and actual installed-wheel loopback behavior.

Review this draft against personal understanding before using it. It records implemented evidence, not independent mastery or production experience.

## Limitations and blockers

Trusted local educational use only; no authentication, multi-user ownership, public backend, automatic migrations, backups or total database-size quota. SQLite serializes writers, and path checks do not eliminate hostile filesystem races. Starlette emits an observed HTTPX TestClient deprecation warning; supported pinned compatibility tests pass. The due-date challenge is absent.

No application, publication or shared-integration blocker remains. Personal learning and the reserved challenge remain pending. Project 021 was not started.
