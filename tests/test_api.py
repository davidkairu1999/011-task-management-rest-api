"""HTTP contracts and persistence tested with isolated synthetic task records."""

import sqlite3
from contextlib import contextmanager
from datetime import timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from task_api.app import create_app


def assert_error(response, status):
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert isinstance(body["error"]["code"], str) and body["error"]["code"]
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def create_task(client, **values):
    response = client.post("/tasks", json={"title": "Synthetic task", **values})
    assert response.status_code == 201, response.text
    return response.json()


def parsed_timestamp(value):
    from datetime import datetime

    timestamp = datetime.fromisoformat(value)
    assert timestamp.tzinfo is not None
    assert timestamp.utcoffset() == timedelta(0)
    return timestamp


def test_health_and_generated_openapi(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health").status_code == 200
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert {"get", "post"} <= set(paths["/tasks"])
    task_path = next(
        value for key, value in paths.items() if key.startswith("/tasks/{")
    )
    assert {"get", "patch", "delete"} <= set(task_path)
    assert client.get("/docs").status_code == 200


def test_crud_defaults_stable_ids_and_delete_body(client, clock):
    first = create_task(client, title="  First synthetic task  ")
    second = create_task(client, title="First synthetic task")
    assert type(first["id"]) is int and first["id"] > 0
    assert second["id"] > first["id"]
    assert set(first) == {
        "id",
        "title",
        "priority",
        "completed",
        "created_at",
        "completed_at",
    }
    assert first["title"] == "First synthetic task"
    assert first["priority"] == "normal"
    assert first["completed"] is False and first["completed_at"] is None
    assert parsed_timestamp(first["created_at"]) == clock.value
    assert client.get(f"/tasks/{first['id']}").json() == first
    update = client.patch(
        f"/tasks/{first['id']}", json={"title": "Renamed", "priority": "high"}
    )
    assert update.status_code == 200
    changed = update.json()
    assert changed["id"] == first["id"] and changed["title"] == "Renamed"
    assert (
        changed["priority"] == "high" and changed["created_at"] == first["created_at"]
    )
    response = client.delete(f"/tasks/{first['id']}")
    assert response.status_code == 204 and response.content == b""
    assert_error(client.get(f"/tasks/{first['id']}"), 404)
    assert client.get(f"/tasks/{second['id']}").status_code == 200


def test_parameterized_title_is_literal_data(client):
    literal = "Synthetic '); DROP TABLE tasks; --"
    task = create_task(client, title=literal)
    assert client.get(f"/tasks/{task['id']}").json()["title"] == literal
    assert client.get("/tasks").json()["total"] == 1
    create_task(client, title="Still usable")


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "a" * 201},
        {"title": None},
        {"title": 123},
        {"title": "bad\nline"},
        {"title": "Valid", "priority": "urgent"},
        {"title": "Valid", "completed": 1},
        {"title": "Valid", "completed": "true"},
        {"title": "Valid", "created_at": "2026-12-02T12:00:00Z"},
        {"title": "Valid", "due_date": "2026-12-03"},
    ],
)
def test_create_validation_rejects_invalid_fields_without_writes(client, body):
    assert_error(client.post("/tasks", json=body), 422)
    assert client.get("/tasks").json()["total"] == 0


def test_title_upper_bound_and_validation_error_does_not_echo_input(client):
    assert len(create_task(client, title="x" * 200)["title"]) == 200
    secret = "synthetic-private-input-do-not-echo"
    response = client.post("/tasks", json={"title": "Valid", "unknown": secret})
    assert_error(response, 422)
    assert secret not in response.text


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": None},
        {"priority": None},
        {"completed": None},
        {"completed": "false"},
        {"id": 5},
    ],
)
def test_patch_rejects_empty_null_and_immutable_fields(client, body):
    task = create_task(client)
    assert_error(client.patch(f"/tasks/{task['id']}", json=body), 422)
    assert client.get(f"/tasks/{task['id']}").json() == task


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
def test_missing_resource_errors_are_consistent(client, method):
    kwargs = {"json": {"title": "Missing"}} if method == "patch" else {}
    assert_error(getattr(client, method)("/tasks/999999", **kwargs), 404)


def test_invalid_integer_id_and_malformed_json(client):
    assert_error(client.get("/tasks/not-an-integer"), 422)
    assert_error(
        client.post(
            "/tasks", content=b'{"title":', headers={"Content-Type": "application/json"}
        ),
        422,
    )


def test_filters_use_intersection_and_totals_precede_pagination(client):
    tasks = [
        create_task(
            client,
            title=f"{priority} {completed}",
            priority=priority,
            completed=completed,
        )
        for priority in ("low", "normal", "high")
        for completed in (False, True)
    ]
    for query, expected in [
        ({"completed": "true"}, [t for t in tasks if t["completed"]]),
        ({"completed": "false"}, [t for t in tasks if not t["completed"]]),
        ({"priority": "high"}, [t for t in tasks if t["priority"] == "high"]),
        (
            {"priority": "low", "completed": "true"},
            [t for t in tasks if t["priority"] == "low" and t["completed"]],
        ),
        (
            {"priority": "normal", "completed": "false"},
            [t for t in tasks if t["priority"] == "normal" and not t["completed"]],
        ),
    ]:
        response = client.get("/tasks", params=query)
        assert response.status_code == 200
        page = response.json()
        assert page["items"] == expected
        assert page["total"] == len(expected)
    filtered = client.get(
        "/tasks", params={"priority": "high", "limit": 1, "offset": 1}
    ).json()
    assert filtered["total"] == 2
    assert filtered["items"] == [tasks[-1]]
    assert filtered["limit"] == 1 and filtered["offset"] == 1


def test_pagination_is_deterministic_for_equal_timestamps(client):
    tasks = [create_task(client, title=f"Synthetic task {i}") for i in range(5)]
    default = client.get("/tasks").json()
    assert default == {"items": tasks, "total": 5, "limit": 20, "offset": 0}
    collected = []
    for offset in (0, 2, 4):
        page = client.get("/tasks", params={"limit": 2, "offset": offset}).json()
        assert page["total"] == 5
        collected.extend(page["items"])
    assert collected == tasks
    assert len({task["id"] for task in collected}) == 5
    assert len({task["created_at"] for task in tasks}) == 1
    assert client.get("/tasks", params={"offset": 5}).json()["items"] == []
    assert (
        client.get("/tasks", params={"limit": 100, "offset": 10000}).status_code == 200
    )


@pytest.mark.parametrize(
    "query",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"offset": 10001},
        {"completed": "unknown"},
        {"priority": "urgent"},
        {"extra": "not-allowed"},
    ],
)
def test_query_validation(client, query):
    assert_error(client.get("/tasks", params=query), 422)


def test_completion_is_idempotent_reopening_clears_and_recompletion_retimes(
    client, clock
):
    task = create_task(client)
    path = f"/tasks/{task['id']}"
    created_at = task["created_at"]
    clock.value += timedelta(hours=1)
    completed = client.patch(path, json={"completed": True}).json()
    first_completion = completed["completed_at"]
    assert completed["completed"] is True
    assert parsed_timestamp(first_completion) == clock.value
    clock.value += timedelta(hours=1)
    repeated = client.patch(path, json={"completed": True}).json()
    assert repeated["completed_at"] == first_completion
    edited = client.patch(
        path, json={"title": "Changed while complete", "priority": "low"}
    ).json()
    assert edited["completed_at"] == first_completion
    clock.value += timedelta(hours=1)
    reopened = client.patch(path, json={"completed": False}).json()
    assert reopened["completed"] is False and reopened["completed_at"] is None
    assert client.patch(path, json={"completed": False}).json()["completed_at"] is None
    clock.value += timedelta(hours=1)
    recompleted = client.patch(path, json={"completed": True}).json()
    assert parsed_timestamp(recompleted["completed_at"]) == clock.value
    assert recompleted["completed_at"] != first_completion
    assert all(
        value["created_at"] == created_at
        for value in [completed, repeated, edited, reopened, recompleted]
    )


def test_initially_completed_task_has_valid_utc_timestamps(client, clock):
    clock.value = clock.value.astimezone(timezone(timedelta(hours=3)))
    task = create_task(client, completed=True)
    assert task["completed"] is True
    assert parsed_timestamp(task["created_at"]) == clock.value
    assert parsed_timestamp(task["completed_at"]) == clock.value


def test_persistence_across_application_recreation(client, db_path, clock):
    first = create_task(client, title="Persisted task", priority="high")
    deleted = create_task(client, title="Deleted task")
    clock.value += timedelta(minutes=30)
    changed = client.patch(f"/tasks/{first['id']}", json={"completed": True}).json()
    assert client.delete(f"/tasks/{deleted['id']}").status_code == 204
    with TestClient(create_app(db_path, clock=clock)) as recreated:
        assert recreated.get(f"/tasks/{first['id']}").json() == changed
        assert recreated.get("/tasks").json()["items"] == [changed]
        assert_error(recreated.get(f"/tasks/{deleted['id']}"), 404)
        next_task = create_task(recreated, title="After restart")
        assert next_task["id"] not in {first["id"], deleted["id"]}


def test_database_open_failure_is_sanitized_503(client, app, monkeypatch):
    private = "synthetic-private-db-path-and-driver-message"

    @contextmanager
    def fail_connection(*, write=False):
        raise sqlite3.OperationalError(private)
        yield  # pragma: no cover

    monkeypatch.setattr(app.state.database, "connection", fail_connection)
    response = client.get("/tasks")
    assert_error(response, 503)
    assert private not in response.text
    assert "OperationalError" not in response.text


def test_failed_write_rolls_back_completed_state_and_title(
    client, app, clock, monkeypatch
):
    original = create_task(client, title="Preserve me")
    path = f"/tasks/{original['id']}"
    original_connection = app.state.database.connection

    @contextmanager
    def fail_before_commit(*, write=False):
        with original_connection(write=write) as connection:
            yield connection
            if write:
                raise sqlite3.OperationalError("synthetic failure after update")

    clock.value += timedelta(hours=1)
    monkeypatch.setattr(app.state.database, "connection", fail_before_commit)
    response = client.patch(path, json={"title": "Must roll back", "completed": True})
    assert_error(response, 503)
    assert "synthetic failure" not in response.text
    monkeypatch.setattr(app.state.database, "connection", original_connection)
    assert client.get(path).json() == original
