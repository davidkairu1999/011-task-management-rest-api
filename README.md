# Project 011 — Task Management REST API

A local REST API for creating, finding, updating and deleting synthetic tasks.
FastAPI validates the HTTP contract, while SQLite preserves task state between
processes. This is an independent Project 100 implementation; it does not import
the earlier command-line task manager.

Quality and release evidence are recorded in [verification](docs/verification.md)
and the [project report](docs/project-report.md). Personal documentation review, code
walkthrough and independent practice remain **pending**.

## Install with Python 3.12

From the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
task-api --version
```

The development requirements pin the complete development environment. Runtime
dependencies are FastAPI, Pydantic and Uvicorn; persistence uses Python's standard
`sqlite3` module. Package and module entry points are equivalent:
`task-api --help` and `python -m task_api --help`.

To install a built wheel into a separate environment:

```bash
python -m build --no-isolation
python3.12 -m venv .qa/wheel-venv
.qa/wheel-venv/bin/python -m pip install dist/project100_task_management_rest_api-1.0.0-py3-none-any.whl
.qa/wheel-venv/bin/python -m task_api --version
```

The wheel declares its runtime dependencies. Use the pinned requirements when
reproducing the exact development dependency set.

## Initialize and run

Choose a new database file in a directory you control. Initialization is explicit
and exclusive: it refuses an existing file, including an empty one. Serving never
creates a missing database or adopts an unrelated database.

```bash
mkdir -p .local-data
task-api init-db --database "$PWD/.local-data/tasks.sqlite3"
task-api serve --database "$PWD/.local-data/tasks.sqlite3" --port 8011
```

Keep the server terminal open. The provided launcher binds only to `127.0.0.1`.
The default port is `8011`; an explicit port must be between `1024` and `65535`.
On later runs, use `serve` with the same database path without repeating
`init-db`. Stop with Ctrl-C.

Interactive documentation is at <http://127.0.0.1:8011/docs>, with the generated
schema at <http://127.0.0.1:8011/openapi.json>. These are local development URLs,
not hosted portfolio demonstrations.

## Try the API

In another terminal, after initializing a fresh empty database:

```bash
curl -i http://127.0.0.1:8011/health

curl -i -X POST http://127.0.0.1:8011/tasks \
  -H 'Content-Type: application/json' \
  -d '{"title":"Read the transaction walkthrough","priority":"high"}'

curl -i 'http://127.0.0.1:8011/tasks?completed=false&priority=high&limit=10&offset=0'
curl -i http://127.0.0.1:8011/tasks/1

curl -i -X PATCH http://127.0.0.1:8011/tasks/1 \
  -H 'Content-Type: application/json' -d '{"completed":true}'

curl -i -X PATCH http://127.0.0.1:8011/tasks/1 \
  -H 'Content-Type: application/json' -d '{"completed":false}'

curl -i -X DELETE http://127.0.0.1:8011/tasks/1
```

Use the ID returned by creation when working with an existing database. These
commands are examples; [the demonstration transcript](docs/demo.txt) records
actual execution rather than invented output.

## API contract

| Method and path | Behavior | Success |
| --- | --- | --- |
| `GET /health` | Checks database availability | `200` |
| `POST /tasks` | Creates a task and returns it | `201` |
| `GET /tasks` | Lists matching tasks in ascending ID order | `200` |
| `GET /tasks/{id}` | Returns one task | `200` |
| `PATCH /tasks/{id}` | Changes supplied fields | `200` |
| `DELETE /tasks/{id}` | Deletes one existing task | `204`, empty body |

Create accepts `title`, optional `priority` (default `normal`) and optional
`completed` (default `false`). Titles are strings with at most 200 characters
before trimming, and must contain 1–200 printable characters after trimming.
Priorities are exactly `low`, `normal` or `high`. Body completion values must be
JSON booleans, not strings or numbers. Unexpected fields are rejected.

Patch accepts the same three fields, requires at least one, and rejects explicit
`null`. Omitted fields retain their existing values. IDs and timestamps are
server-controlled and cannot be supplied through these request models.

Every task returns `id`, `title`, `priority`, `completed`, `created_at` and
`completed_at`. Timestamps are timezone-aware UTC values. An incomplete task has
`completed_at: null`; completion sets the timestamp once, repeating completion
preserves it, and reopening clears it. Creating an already completed task uses
the same instant for creation and completion.

List filters `completed` and `priority` can be combined. `limit` defaults to 20
and permits 1–100; `offset` defaults to 0 and permits 0–10,000. The response is
`{"items": [...], "total": ..., "limit": ..., "offset": ...}`. `total` counts
all matching tasks before pagination. An offset beyond the matching rows returns
an empty `items` list. Unknown query parameters are rejected.

Missing task IDs return `404`, while invalid inputs return `422`. The service
uses a consistent `{"error":{"code":"...","message":"..."}}` error envelope.
Validation errors do not echo submitted values. Database failures return `503`
with `database_unavailable`, without SQL or filesystem details. Bodies over
16 KiB return `413` with `payload_too_large`, including bodies streamed without
`Content-Length`. See the architecture for database safeguards.

## Data and application design

`app.py` adapts HTTP requests and responses, `models.py` defines validation,
`service.py` implements task rules and parameterized SQL, and `database.py`
owns database verification, transactions and connection closure. Each operation
uses its own connection. Mutating operations run in a transaction, so task state
and completion timestamps change together.

The application factory takes an explicit initialized database path and an
optional clock. Importing the package does not choose or create a database.
SQLite constraints provide a second line of validation beneath Pydantic.
Read [architecture](docs/architecture.md) for the schema and transaction flow.

## Check the project

```bash
mkdir -p .qa
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=task_api --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
python -m pip_audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
# Optional: capture a fresh synthetic demonstration.
python scripts/demo.py --output .qa/demo.txt
```

Tests use isolated temporary databases and synthetic requests. They exercise API
behavior, persistence, validation, database failures and completion transitions. Actual
test totals, coverage, dependency audit, installed-wheel checks, loopback smoke
checks and published CI evidence are recorded in the verification document.

## Scope and limitations

This educational MVP is for a trusted local user with synthetic data. It has no
authentication, task ownership, public hosting, backup facility, schema migration
system or distributed storage. SQLite serializes writers; transactions and a
finite lock wait do not make it a high-throughput multi-server database. Bounded
responses and inputs do not impose a total retained-task or database-size quota.
The filesystem checks reduce accidental misuse; they do not defend against a
hostile local process replacing files concurrently.

The reserved independent challenge is **adding `due_date`, overdue filtering,
focused tests and a documented schema upgrade**. It remains unimplemented.
Follow [the learning guide](docs/learning-guide.md) before attempting it.

## References and license

The implementation uses documented [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/),
[Pydantic field validation](https://docs.pydantic.dev/latest/concepts/fields/),
[Python 3.12 SQLite connections](https://docs.python.org/3.12/library/sqlite3.html)
and [SQLite transactions](https://www.sqlite.org/lang_transaction.html).
Project code is provided under the [MIT license](LICENSE).
