"""Task rules and parameterized SQL, one transaction per operation."""

from collections.abc import Callable
from datetime import UTC, datetime

from .database import Database
from .models import TaskCreate, TaskPatch, TaskQuery


def utcnow() -> datetime:
    return datetime.now(UTC)


def timestamp(clock: Callable[[], datetime]) -> str:
    now = clock()
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Clock must return a timezone-aware datetime.")
    return now.astimezone(UTC).isoformat()


class TaskService:
    def __init__(self, database: Database, clock: Callable[[], datetime] = utcnow):
        self.database = database
        self.clock = clock

    def create(self, data: TaskCreate) -> dict:
        now = timestamp(self.clock)
        with self.database.connection(write=True) as connection:
            cursor = connection.execute(
                "INSERT INTO tasks(title,priority,completed,created_at,completed_at) "
                "VALUES (?,?,?,?,?)",
                (
                    data.title,
                    data.priority,
                    data.completed,
                    now,
                    now if data.completed else None,
                ),
            )
            return dict(
                connection.execute(
                    "SELECT * FROM tasks WHERE id=?", (cursor.lastrowid,)
                ).fetchone()
            )

    def get(self, task_id: int) -> dict | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            return dict(row) if row else None

    def list(self, query: TaskQuery) -> dict:
        clauses, values = [], []
        if query.completed is not None:
            clauses.append("completed=?")
            values.append(query.completed)
        if query.priority is not None:
            clauses.append("priority=?")
            values.append(query.priority)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.database.connection() as connection:
            total = connection.execute(
                "SELECT count(*) FROM tasks" + where, values
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT * FROM tasks" + where + " ORDER BY id LIMIT ? OFFSET ?",
                [*values, query.limit, query.offset],
            ).fetchall()
            return {
                "items": [dict(row) for row in rows],
                "total": total,
                "limit": query.limit,
                "offset": query.offset,
            }

    def update(self, task_id: int, data: TaskPatch) -> dict | None:
        with self.database.connection(write=True) as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            if row is None:
                return None
            task = dict(row)
            changes = data.model_dump(exclude_unset=True)
            if "completed" in changes and changes["completed"] != bool(
                task["completed"]
            ):
                completed_at = timestamp(self.clock) if changes["completed"] else None
                if completed_at and datetime.fromisoformat(
                    completed_at
                ) < datetime.fromisoformat(task["created_at"]):
                    raise ValueError("Clock precedes task creation.")
                task["completed_at"] = completed_at
            task.update(changes)
            connection.execute(
                "UPDATE tasks SET title=?,priority=?,completed=?,completed_at=? "
                "WHERE id=?",
                (
                    task["title"],
                    task["priority"],
                    task["completed"],
                    task["completed_at"],
                    task_id,
                ),
            )
            return task

    def delete(self, task_id: int) -> bool:
        with self.database.connection(write=True) as connection:
            return (
                connection.execute("DELETE FROM tasks WHERE id=?", (task_id,)).rowcount
                == 1
            )
