# Architecture — Task Management REST API

## Purpose and boundaries

The service demonstrates a complete HTTP request moving through validation,
business rules and durable storage. It is a local educational API for synthetic
tasks. The supplied launcher binds to `127.0.0.1`; this repository does not deploy
a public backend.

```mermaid
flowchart LR
    Client[Local HTTP client] --> HTTP[Body boundary and error handlers]
    HTTP --> Routes[FastAPI routes]
    Routes --> Models[Pydantic request models]
    Models --> Service[TaskService]
    Service --> Database[Verified SQLite connection and transaction]
    Database --> File[(Explicit task database)]
    Service --> Response[Pydantic response model]
    Response --> Client
```

## Responsibilities and lifecycle

| Module | Responsibility |
| --- | --- |
| `cli.py` | Parses explicit configuration, initializes a new database, or launches the loopback server |
| `app.py` | Constructs the application, injects database and clock, and maps routes to service methods |
| `models.py` | Defines field constraints, enums and request/response shapes |
| `http_support.py` | Bounds incoming requests and produces consistent sanitized errors |
| `service.py` | Implements task transitions and parameterized SQL queries |
| `database.py` | Checks database ownership/schema, opens connections, and controls transactions and cleanup |

`create_app(database_path, clock=...)` requires an already initialized database.
There is no implicit database filename, import-time database creation or shared
global connection. Database connections are acquired, used and closed within each
synchronous service operation. This keeps a default thread-bound SQLite
connection in the worker that created it. The health route opens a connection and
runs a small query, so it tests database availability as well as HTTP routing.

The app holds configuration and a database wrapper, not a permanently open
connection that needs shutdown disposal. Per-operation cleanup is explicit:
Python's SQLite connection context manager alone does not close a connection.
This distinction is explained in the [Python SQLite documentation](https://docs.python.org/3.12/library/sqlite3.html#how-to-use-the-connection-context-manager).

## Task data model

| Field | Meaning and invariant |
| --- | --- |
| `id` | Positive `INTEGER PRIMARY KEY AUTOINCREMENT`; not editable through HTTP |
| `title` | Trimmed, nonempty printable text, at most 200 characters |
| `priority` | Exactly `low`, `normal` or `high` |
| `completed` | SQLite boolean represented by integer 0 or 1 |
| `created_at` | Server-generated timezone-aware UTC creation time |
| `completed_at` | UTC completion time, or `NULL` while incomplete |

Pydantic validates the public contract before calling the service. SQL constraints
also enforce title length, priority membership, boolean storage and agreement
between completion state and a nullable completion timestamp. Timezone awareness
and chronological ordering are application rules rather than SQLite datetime
constraints. Validation at different boundaries gives clients predictable
failures while also protecting persisted rows from inconsistent writes.

`AUTOINCREMENT` avoids reusing an automatically generated identifier from a
previously committed deleted row. The `tasks_filters` index covers completion,
priority and ID. It helps queries with compatible filter prefixes; it is not a
claim that every filter combination uses the same efficient plan.

Clock values must be timezone-aware and are normalized to UTC. The service
rejects a completion instant earlier than the task's creation. Clients cannot
set timestamps directly. The injected clock makes transitions testable without
sleeping or relying on the machine's current time.

## Creation and mutation flow

Creating a task validates the request, takes one clock reading and inserts the
row. If the request starts completed, creation and completion use that same
instant. The service reads the inserted row by its generated ID and returns it
through the response model.

Updating begins by reading the existing row within the same write transaction
that will update it. Pydantic tracks which fields the caller actually supplied;
`model_dump(exclude_unset=True)` preserves omitted values. An empty patch or
explicit `null` is invalid.

| Old state | Requested state | Completion timestamp |
| --- | --- | --- |
| Incomplete | Complete | Set to current UTC clock value |
| Complete | Complete | Preserve original value |
| Complete | Incomplete | Clear to `NULL` |
| Incomplete | Incomplete | Keep `NULL` |
| Either | Completion omitted | Preserve current value |

Reading before updating is necessary for these transition rules. Keeping both
steps inside one transaction prevents two writers from independently calculating
changes from stale state. A failed write rolls back the operation.

Deletion checks the affected-row count: one deleted row produces `204` with no
body; a missing row produces `404`. Repeating deletion therefore returns `404`.
That is compatible with the resource remaining absent after both requests.

## SQL, filtering and pagination

Client values always occupy SQL placeholders. The only dynamically assembled SQL
fragments are fixed application-owned filter clauses. Input never becomes a
column name, ordering expression or executable SQL syntax.

Listing combines optional completion and priority filters with `AND`. The count
and selected page use the same filter and read transaction, so they see a
consistent snapshot within that request. Rows are ordered by ID before applying
`LIMIT` and `OFFSET`, making ordering deterministic. `total` is the complete
matching count, not the page length. An empty matching set is a successful empty
page rather than a missing-resource error.

`limit` is 1–100 and `offset` is 0–10,000. These limits bound each returned page;
they do not cap total retained rows. Offset pagination is easy to understand but
later inserts/deletes can change pages between separate requests. A cursor-based
design would be an extension, not a feature claimed here.

## Database safety and concurrency

Initialization and normal opening are separate operations. `init-db` exclusively
creates a new owned database; serving refuses missing, unrelated or incompatible
databases. Database identity and schema validation prevent accidental use of an
arbitrary SQLite file. The marker is an application-ownership convention, not
cryptographic proof that a hostile party could not forge it.

New databases are created with owner-only `0600` permissions. Parent directories
must already exist and cannot be symlinks. Database files must be regular files
with one hard link; on POSIX systems they must belong to the current user and
grant no group/other permissions. `..` traversal is rejected. Initialization also
refuses preexisting `-journal`, `-wal` or `-shm` companion paths. Existing companion
files must satisfy the same regular-file, ownership and permission checks.

The constructor initially opens with SQLite URI `mode=ro`, then checks
`application_id=0x5031300B`, `user_version=1` and the expected schema definitions.
The application ID and user version are documented SQLite metadata facilities;
see the [application ID pragma](https://www.sqlite.org/pragma.html#pragma_application_id).
Each later operation rechecks path safety and the database's device/inode identity
before opening with `mode=rw`, which cannot create a missing file. The application
does not silently repair or replace an incompatible database.

Write operations use `BEGIN IMMEDIATE` to acquire SQLite's writer transaction
before their read/check/write sequence. Read operations use `BEGIN` with
`query_only` enabled. SQLite permits multiple readers but only one writer at a
time; the 5,000 ms busy timeout bounds lock waiting per busy operation. Expected database failures are converted
to sanitized application errors. The application does not retry mutations
silently or claim distributed concurrency guarantees. See
[SQLite transaction behavior](https://www.sqlite.org/lang_transaction.html).

The wrapper closes connections on success and failure and rolls back unfinished
mutations. Foreign-key enforcement is configured per connection, even though this
single-table project has no relationships yet. SQLite documents why enforcement
must be enabled on each connection, before starting a transaction, in its
[foreign-key guide](https://www.sqlite.org/foreignkeys.html).

Filesystem and schema checks are intended to prevent mistakes by a trusted local
operator. They are not a sandbox for malicious database files or a defense against
another process replacing files between checks. Database files should stay in a
directory controlled by the user.

## HTTP validation and errors

Request models reject unexpected fields. Titles are checked for type, length,
printability and nonempty content after trimming. Request-body booleans use a
strict boolean type, so `"true"` and `1` are not accepted in place of JSON `true`.
Query strings have their own parsing contract because URL values arrive as text.

The request boundary limits bodies to 16 KiB before JSON-model validation. Model
string limits alone would not prevent a much larger body from being read and
parsed. The middleware checks declared length and counts received chunks, including
bodies without `Content-Length`. Oversized bodies produce `413`; malformed or
duplicate length headers produce `400`. The bound covers application body
buffering, not every byte already buffered by the network server.

Handled errors use `{"error":{"code":"...","message":"..."}}`.
The custom validation handler returns public messages without the submitted body
or raw validation input. FastAPI's [error-handling documentation](https://fastapi.tiangolo.com/tutorial/handling-errors/)
shows that validation exceptions contain the received body; returning or logging
that exception wholesale would therefore be inappropriate for a reusable API
boundary. SQL statements and local database paths are not public error details.
Validation produces `422 / invalid_request`; body limits produce
`413 / payload_too_large`; storage exceptions produce
`503 / database_unavailable`. Missing tasks and unsupported methods map to `404`
and `405`. The launcher disables access logs and keeps Uvicorn logging at warning
level; this is not a general-purpose sensitive-data logging system.

Explicit response models also check outgoing data, catching an implementation
mistake instead of silently changing the HTTP contract. This check is separate
from database constraints and request validation.

## Trade-offs and extensions

Plain `sqlite3` keeps SQL, transactions and indexes visible to a beginner. A
service class keeps routes small without introducing a separate repository class
for every SQL statement. Operation-scoped connections simplify thread ownership
and testing, at the cost of repeated small connection setup work.

There is no authentication, multi-user isolation, total database-size quota,
automatic migration or backup/restore workflow. Synthetic localhost use is the
intended operating boundary. Client pagination bounds are not storage quotas.

The reserved learner challenge is to add `due_date` and overdue filtering with
focused tests and a documented schema upgrade. It is intentionally absent from
the current models, schema and routes.
