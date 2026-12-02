"""Application factory and thin HTTP routes; no implicit database location."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi import Path as ApiPath

from .database import Database
from .http_support import install_handlers
from .models import (
    ErrorResponse,
    Health,
    Task,
    TaskCreate,
    TaskPage,
    TaskPatch,
    TaskQuery,
)
from .service import TaskService, utcnow

TaskId = Annotated[int, ApiPath(gt=0, le=9_223_372_036_854_775_807)]


def create_app(
    database_path: Path, *, clock: Callable[[], datetime] = utcnow
) -> FastAPI:
    database = Database(database_path)
    service = TaskService(database, clock)
    app = FastAPI(
        title="Project 011 — Task Management REST API",
        version="1.0.0",
        responses={code: {"model": ErrorResponse} for code in (404, 413, 422, 503)},
    )
    app.state.database = database
    install_handlers(app)

    @app.get("/health", response_model=Health)
    def health():
        with database.connection() as connection:
            connection.execute("SELECT 1").fetchone()
        return {"status": "ok"}

    @app.post("/tasks", response_model=Task, status_code=201)
    def create_task(data: TaskCreate):
        return service.create(data)

    @app.get("/tasks", response_model=TaskPage)
    def list_tasks(query: Annotated[TaskQuery, Query()]):
        return service.list(query)

    @app.get("/tasks/{task_id}", response_model=Task)
    def get_task(task_id: TaskId):
        task = service.get(task_id)
        if task is None:
            raise HTTPException(404, "Task not found.")
        return task

    @app.patch("/tasks/{task_id}", response_model=Task)
    def update_task(task_id: TaskId, data: TaskPatch):
        task = service.update(task_id, data)
        if task is None:
            raise HTTPException(404, "Task not found.")
        return task

    @app.delete("/tasks/{task_id}", status_code=204)
    def delete_task(task_id: TaskId):
        if not service.delete(task_id):
            raise HTTPException(404, "Task not found.")
        return Response(status_code=204)

    return app
