"""Synthetic, explicitly initialized SQLite files only."""

import os
import sqlite3
from pathlib import Path
from unittest.mock import Mock

import pytest

from task_api import database
from task_api.database import (
    APPLICATION_ID,
    BUSY_TIMEOUT_MS,
    SCHEMA_VERSION,
    Database,
    DatabaseError,
    initialize_database,
)


def insert(
    connection,
    *,
    title="Synthetic task",
    priority="normal",
    completed=0,
    completed_at=None,
):
    return connection.execute(
        "INSERT INTO tasks(title, priority, completed, created_at, completed_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (title, priority, completed, "2026-12-02T12:00:00+00:00", completed_at),
    ).lastrowid


def test_explicit_initialization_metadata_permissions_and_connection_lifecycle(
    tmp_path,
):
    path = tmp_path / "owned.sqlite3"
    initialize_database(path)
    db = Database(path)
    assert path.stat().st_mode & 0o777 == 0o600
    for write in (False, True):
        with db.connection(write=write) as connection:
            assert connection.row_factory is sqlite3.Row
            assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert (
                connection.execute("PRAGMA busy_timeout").fetchone()[0]
                == BUSY_TIMEOUT_MS
            )
            assert (
                connection.execute("PRAGMA application_id").fetchone()[0]
                == APPLICATION_ID
            )
            assert (
                connection.execute("PRAGMA user_version").fetchone()[0]
                == SCHEMA_VERSION
            )
            assert connection.in_transaction
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")


def test_transaction_commit_rollback_and_read_only_scope(db_path):
    db = Database(db_path)
    with db.connection(write=True) as connection:
        identifier = insert(connection)
    with db.connection() as connection:
        assert (
            connection.execute(
                "SELECT title FROM tasks WHERE id=?", (identifier,)
            ).fetchone()["title"]
            == "Synthetic task"
        )
        with pytest.raises(sqlite3.OperationalError):
            insert(connection)
    with pytest.raises(RuntimeError, match="synthetic failure"):
        with db.connection(write=True) as failed_connection:
            insert(failed_connection, title="Must roll back")
            raise RuntimeError("synthetic failure")
    with pytest.raises(sqlite3.ProgrammingError):
        failed_connection.execute("SELECT 1")
    with db.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 1


@pytest.mark.parametrize(
    "values",
    [
        {"title": ""},
        {"title": "x" * 201},
        {"priority": "urgent"},
        {"completed": 2},
        {"completed": 1, "completed_at": None},
        {"completed": 0, "completed_at": "2026-12-02T12:00:00+00:00"},
    ],
)
def test_database_constraints_roll_back_invalid_records(db_path, values):
    with pytest.raises(sqlite3.IntegrityError):
        with Database(db_path).connection(write=True) as connection:
            insert(connection, **values)
    with Database(db_path).connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_initialization_never_overwrites_existing_file(tmp_path):
    path = tmp_path / "unrelated.txt"
    path.write_text("unrelated synthetic content")
    original = path.read_bytes()
    with pytest.raises(DatabaseError):
        initialize_database(path)
    assert path.read_bytes() == original


@pytest.mark.parametrize("suffix", ["-journal", "-wal", "-shm"])
def test_initialization_refuses_preexisting_companion_files(tmp_path, suffix):
    path = tmp_path / "owned.sqlite3"
    companion = Path(str(path) + suffix)
    companion.write_text("unrelated synthetic companion")
    with pytest.raises(DatabaseError, match="companion"):
        initialize_database(path)
    assert not path.exists()
    assert companion.read_text() == "unrelated synthetic companion"


def test_missing_unrelated_corrupt_and_unsupported_databases_are_not_adopted(
    tmp_path, db_path
):
    with pytest.raises(DatabaseError):
        Database(tmp_path / "absent.sqlite3")
    corrupt = tmp_path / "corrupt.sqlite3"
    corrupt.write_bytes(b"synthetic non-database")
    corrupt.chmod(0o600)
    with pytest.raises(DatabaseError):
        Database(corrupt)
    assert corrupt.read_bytes() == b"synthetic non-database"
    unrelated = tmp_path / "other.sqlite3"
    with sqlite3.connect(unrelated) as connection:
        connection.execute("CREATE TABLE unrelated(value TEXT)")
    unrelated.chmod(0o600)
    before = unrelated.read_bytes()
    with pytest.raises(DatabaseError, match="unrelated"):
        Database(unrelated)
    assert unrelated.read_bytes() == before
    with sqlite3.connect(db_path) as connection:
        connection.execute("PRAGMA user_version = 2")
    with pytest.raises(DatabaseError, match="unsupported"):
        Database(db_path)


@pytest.mark.parametrize(
    "sql",
    [
        "CREATE TABLE extra(value TEXT)",
        "CREATE VIEW extra AS SELECT * FROM tasks",
        "CREATE TRIGGER extra AFTER INSERT ON tasks BEGIN SELECT 1; END",
        "CREATE TABLE sqliteXunrelated(value TEXT)",
    ],
)
def test_schema_verification_rejects_extra_objects_including_views_and_triggers(
    db_path, sql
):
    with sqlite3.connect(db_path) as connection:
        connection.execute(sql)
    with pytest.raises(DatabaseError, match="schema"):
        Database(db_path)


def test_unsafe_file_parent_links_hardlinks_and_permissions(tmp_path, db_path):
    link = tmp_path / "linked.sqlite3"
    link.symlink_to(db_path)
    with pytest.raises(DatabaseError):
        Database(link)
    parent_link = tmp_path / "linked-parent"
    parent_link.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(DatabaseError):
        Database(parent_link / db_path.name)
    with pytest.raises(DatabaseError):
        initialize_database(parent_link / "new.sqlite3")
    hard = tmp_path / "hard.sqlite3"
    os.link(db_path, hard)
    with pytest.raises(DatabaseError):
        Database(db_path)
    hard.unlink()
    db_path.chmod(0o644)
    with pytest.raises(DatabaseError, match="permissions"):
        Database(db_path)
    with pytest.raises(DatabaseError):
        Database(tmp_path / ".." / db_path.name)
    with pytest.raises(DatabaseError):
        initialize_database(tmp_path / "missing-parent" / "new.sqlite3")
    fifo = tmp_path / "fifo.sqlite3"
    os.mkfifo(fifo)
    with pytest.raises(DatabaseError):
        Database(fifo)


def test_existing_db_companions_reject_symlinks(db_path, tmp_path):
    companion = Path(str(db_path) + "-journal")
    companion.symlink_to(tmp_path / "absent")
    with pytest.raises(DatabaseError):
        Database(db_path)


def test_unowned_database_is_refused(db_path, monkeypatch):
    actual_uid = os.getuid()
    monkeypatch.setattr(database.os, "getuid", lambda: actual_uid + 1)
    with pytest.raises(DatabaseError, match="owned"):
        Database(db_path)


def test_file_replacement_requires_reverification(db_path):
    db = Database(db_path)
    db_path.rename(db_path.with_suffix(".old"))
    initialize_database(db_path)
    with pytest.raises(DatabaseError, match="changed"):
        with db.connection():
            pass


def test_schema_creation_failure_cleans_only_new_file_and_is_sanitized(
    tmp_path, monkeypatch
):
    path = tmp_path / "new.sqlite3"
    unrelated = tmp_path / "keep.txt"
    unrelated.write_text("keep")
    monkeypatch.setattr(database, "_TASKS_SQL", "invalid synthetic-private SQL")
    with pytest.raises(DatabaseError) as raised:
        initialize_database(path)
    assert "synthetic-private" not in str(raised.value)
    assert not path.exists()
    assert unrelated.read_text() == "keep"


def test_pragma_failure_closes_opened_connection(tmp_path, monkeypatch):
    fake = Mock()
    fake.execute.side_effect = sqlite3.OperationalError("synthetic-private detail")
    monkeypatch.setattr(database.sqlite3, "connect", lambda *args, **kwargs: fake)
    with pytest.raises(sqlite3.OperationalError):
        database._open(tmp_path / "synthetic.sqlite3", "rw")
    fake.close.assert_called_once()


def test_constructor_is_read_only_then_operations_use_existing_rw_uri(
    db_path, monkeypatch
):
    calls = []
    original = database.sqlite3.connect

    def record(connection_uri, **kwargs):
        calls.append((connection_uri, kwargs))
        return original(connection_uri, **kwargs)

    monkeypatch.setattr(database.sqlite3, "connect", record)
    db = Database(db_path)
    with db.connection():
        pass
    assert calls[0][0].endswith("?mode=ro")
    assert calls[1][0].endswith("?mode=rw")
    assert all(kwargs["uri"] for _, kwargs in calls)


def test_journal_disappearance_does_not_become_a_database_failure(db_path, monkeypatch):
    journal = Path(str(db_path) + "-journal")
    original_exists = Path.exists

    def stale_exists(path):
        # Model an existence probe that ran immediately before SQLite removed it.
        # The subsequent metadata lookup sees the now-absent journal.
        return True if path == journal else original_exists(path)

    monkeypatch.setattr(Path, "exists", stale_exists)
    with Database(db_path).connection() as connection:
        assert connection.execute("SELECT 1").fetchone()[0] == 1
