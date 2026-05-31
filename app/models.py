"""Database tables for choresapp.

A SQLModel class is two things at once: a Pydantic model (so FastAPI can
validate incoming form data) AND a SQLAlchemy table (so it maps to a row
in SQLite). We describe the shape of a "task" once, here, and the rest of
the app reuses it for both jobs.
"""

from datetime import date, datetime, timezone
from enum import Enum

from sqlmodel import Field, SQLModel


class Priority(str, Enum):
    """How urgent a task is. Drives sort order and color coding in the UI."""

    high = "high"
    medium = "medium"
    low = "low"


class Area(str, Enum):
    """Which part of the household a task belongs to — for grouping/filtering.

    A fixed, editable set. Add/rename members here and the add form, filter
    chips, and item meta all pick the change up automatically.
    """

    kitchen = "kitchen"
    cleaning = "cleaning"
    yard = "yard"
    bills = "bills"
    pets = "pets"
    errands = "errands"
    maintenance = "maintenance"
    other = "other"


class Status(str, Enum):
    """Whether a task is still open or finished."""

    todo = "todo"
    done = "done"


class Recurrence(str, Enum):
    """How often a chore repeats. `none` = a one-off task."""

    none = "none"
    daily = "daily"
    weekly = "weekly"
    biweekly = "biweekly"
    monthly = "monthly"


class Task(SQLModel, table=True):
    """One household task or chore we're keeping track of.

    `table=True` is what tells SQLModel to create a real database table for
    this class (not just an in-memory validation model).
    """

    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True)              # indexed: we search by title
    description: str = ""                        # free text, optional
    priority: Priority = Priority.medium
    area: Area = Area.other
    status: Status = Status.todo
    recurrence: Recurrence = Recurrence.none
    # Optional target date; drives overdue highlighting and active sort.
    due_date: date | None = Field(default=None)
    # The visible "date of entry".
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    # Set when the task is marked done; null while still open.
    completed_at: datetime | None = Field(default=None)
