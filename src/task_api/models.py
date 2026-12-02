"""Bounded requests and explicit API response contracts."""

from enum import StrEnum
from typing import Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)


class Priority(StrEnum):
    low = "low"
    normal = "normal"
    high = "high"


def clean_title(value: str) -> str:
    value = value.strip()
    if not value or len(value) > 200 or not value.isprintable():
        raise ValueError("Title must contain 1–200 printable characters.")
    return value


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    title: str = Field(max_length=200)
    priority: Priority = Priority.normal
    completed: StrictBool = False

    _title = field_validator("title")(clean_title)


class TaskPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    title: str | None = Field(default=None, max_length=200)
    priority: Priority | None = None
    completed: StrictBool | None = None

    @field_validator("title")
    @classmethod
    def title_value(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Explicit null is not supported.")
        return clean_title(value)

    @model_validator(mode="after")
    def supplied_fields(self) -> Self:
        if not self.model_fields_set or any(
            getattr(self, name) is None for name in self.model_fields_set
        ):
            raise ValueError("Supply at least one non-null field.")
        return self


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=200)
    priority: Priority
    completed: bool
    created_at: AwareDatetime
    completed_at: AwareDatetime | None


class TaskQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    completed: bool | None = None
    priority: Priority | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=10_000)


class TaskPage(BaseModel):
    items: list[Task]
    total: int = Field(ge=0)
    limit: int
    offset: int


class Health(BaseModel):
    status: str = "ok"


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
