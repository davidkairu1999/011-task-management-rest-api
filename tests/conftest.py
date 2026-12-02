"""Synthetic SQLite databases and deterministic API clock for every test."""

from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from task_api.database import initialize_database

from task_api.app import create_app


@dataclass
class MutableClock:
    value: datetime = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.value


@pytest.fixture
def clock():
    return MutableClock()


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "synthetic-tasks.sqlite3"
    initialize_database(path)
    return path


@pytest.fixture
def app(db_path, clock):
    return create_app(db_path, clock=clock)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
