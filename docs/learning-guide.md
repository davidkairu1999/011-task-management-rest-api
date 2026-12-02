# Learning guide — Task Management REST API

Personal learning is **pending**. Having an implementation and automated tests
does not establish that you have reviewed the documentation, walked through the
code or independently changed it. Keep all three learning flags pending until
you have actually completed and verified those activities.

## What is new in this project?

A REST API exposes operations through HTTP. The method expresses the operation,
the path identifies a collection or resource, the status code summarizes the
outcome, and JSON carries structured data. A terminal client and a browser
application can use the same API contract.

FastAPI connects a request to a Python function. Pydantic turns input into a
validated model before business logic runs. SQLite stores rows beyond the life
of the process. The service layer translates a valid request into a task operation
without needing to know how an HTTP response is transported.

| Concept | Concrete example in this project |
| --- | --- |
| Resource and representation | `/tasks/1` identifies a task; its JSON is one representation |
| Status codes | Creation is `201`; a missing ID is `404`; successful deletion is `204` |
| Request and response models | `TaskCreate` accepts client fields; `Task` includes server-owned fields |
| Validation boundaries | HTTP models reject invalid input; SQL constraints protect persisted rows |
| Partial updates | An omitted field keeps its value; explicit `null` is rejected |
| Transactions | Read current completion state and write its new state atomically |
| Parameterized SQL | Task text is bound to `?`, not pasted into executable SQL |
| Dependency injection | A fake clock supplies exact timestamps during tests |
| Pagination | A filtered count and a bounded, deterministically ordered page |
| Durable state | Recreate the app against the same database and find the same task |
| Packaging | An installed wheel can run without importing source from the checkout |

## Read the source in this order

1. Read the README and run the documented synthetic request sequence. Observe the
   HTTP status line as well as the JSON body.
2. Read `src/task_api/models.py`. Separate client-controlled fields from
   server-controlled fields. Find the difference between create and patch models.
3. Read `src/task_api/app.py`. Follow each route to its service method and response
   model. Identify where a missing task becomes a `404`.
4. Read `src/task_api/service.py`. Trace one creation and one completion update.
   Locate bound SQL parameters, the injected clock and `exclude_unset=True`.
5. Read `src/task_api/database.py`. Follow initialization separately from opening
   an existing database. Identify where a transaction begins, commits, rolls back
   and closes its connection.
6. Read `src/task_api/http_support.py`. Explain why a byte limit and sanitized
   validation handler are separate from Pydantic's field rules.
7. Read `src/task_api/cli.py`, `__main__.py` and `pyproject.toml`. Connect the console
   command to the package's entry point and explicit configuration.
8. Read `tests/`, then the verification and demonstration documents. Distinguish a
   unit-level service check, an in-process HTTP check and an installed server
   smoke check.

## Follow one request by hand

Trace `PATCH /tasks/1` with `{"completed":true}`. First, the body boundary checks
the incoming request size. Pydantic checks that completion is a real JSON boolean
and that at least one supported non-null field was supplied. The route passes the
validated model to the service.

The service opens a write transaction and reads the current task. If it is missing,
the route returns `404`. If it exists and was incomplete, the service obtains a
UTC completion time and writes both fields together. If it was already complete,
the original time stays unchanged. The response model validates the result before
FastAPI serializes it. The database connection is closed after the operation.

Explain why the read and write must belong to the same transaction. Then explain
why the service does not need the current time when completion is repeated.

## Prediction exercises

Write down your expected status code and resulting state before sending requests.
Use an isolated synthetic database, never an unrelated local file.

1. Create `{"title":"  Read SQL  "}`. What title and priority should return?
2. Create a task with `"completed":"false"`. How does this differ from the query
   string `?completed=false`?
3. Patch with `{}`, then `{"title":null}`, then `{"priority":"high"}`. Which
   requests are valid, and which fields change?
4. Complete a task twice with different clock readings. Reopen it, then complete
   it again. Predict all four completion timestamps.
5. Create four tasks with different completion states and priorities. Apply both
   filters with `limit=1`. Is `total` necessarily one?
6. Delete an existing task twice. Predict both status codes and the final state.
7. Stop and recreate the application using the same database. Which values should
   persist? What would an in-memory database change?
8. Start the server with an unrelated SQLite file, an existing empty file or a
   missing file. Why should none silently become a task database?

After predicting, compare your observations with the source. Record where your
mental model was wrong before changing any implementation.

## Debugging exercises

Use temporary copies or isolated test databases and make one change at a time.
Restore the baseline before moving to the next exercise.

1. **Missing field versus null:** inspect `model_fields_set` for a valid one-field
   patch. Explain why default `None` does not mean the client requested null.
2. **Repeated completion:** imagine moving the clock call outside the transition
   condition. Identify the existing invariant and assertion that should fail.
3. **SQL data versus SQL code:** submit a printable title containing a quote and
   SQL-looking text. Verify it remains title data; locate the placeholder that
   makes this safe. Do not replace it with string interpolation.
4. **Lost ordering:** inspect how a list could become unpredictable without
   `ORDER BY id`, even if a small local sample appears sorted.
5. **Locked database:** hold a write transaction in an isolated test database and
   call the API through another connection. Observe the finite failure behavior
   and sanitized response. Always release the test lock in cleanup.
6. **Connection cleanup:** compare `with connection:` with the project's wrapper.
   Find the explicit close and explain why commit/rollback does not imply close.
7. **Validation leakage:** send a deliberately invalid synthetic value. Confirm
   the response does not echo it, then locate the custom handler responsible.
8. **Installed package:** run the installed wheel from outside the checkout using
   isolated Python. Explain why importing successfully from the repository alone
   would not prove that the wheel contains the package.

## Interview questions

Prepare your own explanation and a source reference for each answer.

- Why return `201`, `204`, `404` and `422` in these particular situations?
- How does `PATCH` distinguish omitted fields from supplied values?
- Why does repeating completion preserve the timestamp, while reopening clears it?
- What does a transaction guarantee here? What does it not guarantee across two
  separate HTTP requests?
- Why are SQL placeholders safe for values but not a general way to choose SQL
  table names or sort expressions?
- Why validate at both the HTTP and database boundaries?
- Why inject a clock instead of sleeping in timestamp tests?
- What makes pagination deterministic, and what can still change between pages?
- Why is a custom validation-error response useful even with hidden input in
  Pydantic's string error representation?
- Why does the app require explicit database initialization and ownership checks?
- Why use separate connections per operation rather than sharing one connection
  across worker threads?
- What evidence distinguishes passing source tests from a correctly packaged,
  installed and running application?

## Reserved independent challenge — not implemented

Add a `due_date` field and overdue-task filtering. This work belongs to you after
your source walkthrough; the current implementation deliberately does not include
it.

Before coding, define whether `due_date` is a calendar date or a timezone-aware
instant, whether completed tasks can be overdue, what the exact boundary means,
and how omitted versus explicit-null updates should behave. Write those decisions
down rather than inheriting them accidentally from a parser.

Design and document a schema upgrade that preserves existing tasks. Explain how
the application identifies the old version, upgrades only its own compatible
database and handles failure. Do not solve this by silently deleting data or
weakening ownership checks.

Add focused tests for existing-data migration, invalid due dates, absent due dates,
the overdue boundary, completion state, combined filters and pagination. Use the
injected clock. Run the quality and packaging checks and explain the change in
your own words before marking independent practice complete.

## Personal learning record

| Activity | Status | Evidence to add after doing it |
| --- | --- | --- |
| Documentation review | Pending | Your notes and questions |
| Personal source walkthrough | Pending | Your explanation of a full request and transaction |
| Independent challenge | Pending | Your implementation, tests and schema-upgrade explanation |

Publication is engineering evidence, not a claim of personal mastery. The project
may become **Implemented** after release verification; it must not become
**Completed** until these learning activities have genuinely been verified.

## Primary references

- [FastAPI request bodies](https://fastapi.tiangolo.com/tutorial/body/)
- [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Pydantic fields](https://docs.pydantic.dev/latest/concepts/fields/)
- [Pydantic strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/)
- [Python 3.12 sqlite3](https://docs.python.org/3.12/library/sqlite3.html)
- [SQLite transactions](https://www.sqlite.org/lang_transaction.html)
