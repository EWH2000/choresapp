"""FastAPI application for choresapp — household tasks & chores.

Everything is server-rendered HTML. Each route returns a rendered Jinja2
template — either the whole page (`index.html`) or just the lists fragment
(`_lists.html`). HTMX on the page swaps that fragment in without a full
reload, so there's no hand-written JSON-to-DOM glue.

The lists fragment holds BOTH the active list and the Done section, so a
single HTMX target (`#lists`) keeps the two in sync after any change — no
out-of-band swaps needed.
"""

import calendar
import mimetypes
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, col, select

from app.db import get_session, init_db
from app.models import Area, Priority, Recurrence, Status, Task

# How many days each recurrence adds. `monthly` is handled separately so it
# lands on the same day-of-month rather than a fixed 30 days.
_RECUR_DAYS = {
    Recurrence.daily: 1,
    Recurrence.weekly: 7,
    Recurrence.biweekly: 14,
}

# Active-list sort: lower number = higher up. Used as a tiebreaker after the
# due date so urgent things float when due dates match (or are both unset).
_PRIORITY_RANK = {Priority.high: 0, Priority.medium: 1, Priority.low: 2}

# Cap on how many finished tasks the Done section shows (newest first).
_DONE_LIMIT = 50


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hook. On startup, ensure the DB tables exist."""
    init_db()
    yield


# Serve the PWA manifest with the correct type; StaticFiles guesses from
# this registry and Python doesn't know .webmanifest by default.
mimetypes.add_type("application/manifest+json", ".webmanifest")

app = FastAPI(title="choresapp", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


def _add_months(d: date, months: int) -> date:
    """Return `d` shifted forward by `months`, clamping the day-of-month.

    e.g. Jan 31 + 1 month → Feb 28/29 (no dateutil dependency needed).
    """
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(d.day, last_day))


def _next_due(base: date, recurrence: Recurrence) -> date:
    """Next due date for a recurring chore, measured from `base`."""
    if recurrence == Recurrence.monthly:
        return _add_months(base, 1)
    return base + timedelta(days=_RECUR_DAYS[recurrence])


def _active_sort_key(task: Task):
    """Order open tasks: by due date (soonest first, undated last), then
    priority (high→low), then oldest-entered first.

    `due_date or date.max` pushes tasks with no due date to the bottom of the
    dated ones while keeping a stable order among themselves.
    """
    return (
        task.due_date or date.max,
        _PRIORITY_RANK[task.priority],
        task.created_at,
    )


def _lists_context(session: Session, q: str = "", area: str = "",
                   priority: str = "") -> dict:
    """Build the template context for `_lists.html`: the filtered active
    tasks (sorted for display) plus the most recent finished tasks.

    Search/area/priority filters apply to the ACTIVE list only — the Done
    section is always the recent history, unfiltered, so nothing "vanishes"
    from history just because a filter is set.
    """
    statement = select(Task).where(Task.status == Status.todo)
    q = q.strip()
    if q:
        # ilike = case-insensitive match; %term% = "contains".
        statement = statement.where(col(Task.title).ilike(f"%{q}%"))
    if area:
        try:
            statement = statement.where(Task.area == Area(area))
        except ValueError:
            pass                        # unknown area → no filter
    if priority:
        try:
            statement = statement.where(Task.priority == Priority(priority))
        except ValueError:
            pass                        # unknown priority → no filter

    active = sorted(session.exec(statement).all(), key=_active_sort_key)

    done = list(session.exec(
        select(Task)
        .where(Task.status == Status.done)
        .order_by(col(Task.completed_at).desc())
        .limit(_DONE_LIMIT)
    ).all())

    return {"active": active, "done": done, "today": date.today()}


@app.get("/health")
def health():
    """Liveness check for the container healthcheck and monitoring."""
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index(request: Request, session: Session = Depends(get_session)):
    """The full page: add form, filter controls, active list + Done section."""
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "areas": list(Area),
            "priorities": list(Priority),
            "recurrences": list(Recurrence),
            **_lists_context(session),
        },
    )


@app.get("/tasks", response_class=HTMLResponse)
def list_tasks(
    request: Request,
    q: str = "",
    area: str = "",
    priority: str = "",
    session: Session = Depends(get_session),
):
    """The lists fragment, optionally narrowing the active list by search,
    area, or priority. This is the HTMX swap target for #lists.
    """
    return templates.TemplateResponse(
        request,
        "_lists.html",
        _lists_context(session, q=q, area=area, priority=priority),
    )


@app.post("/tasks", response_class=HTMLResponse)
def create_task(
    request: Request,
    title: str = Form(...),
    description: str = Form(""),
    priority: Priority = Form(Priority.medium),
    area: Area = Form(Area.other),
    recurrence: Recurrence = Form(Recurrence.none),
    due_date: str = Form(""),
    session: Session = Depends(get_session),
):
    """Add a task from the form, then return the refreshed lists."""
    title = title.strip()
    if title:                           # ignore an empty submit, don't error
        due = None
        if due_date.strip():
            try:
                due = date.fromisoformat(due_date.strip())
            except ValueError:
                due = None              # unparseable date → leave undated
        session.add(Task(
            title=title,
            description=description.strip(),
            priority=priority,
            area=area,
            recurrence=recurrence,
            due_date=due,
        ))
        session.commit()
    return templates.TemplateResponse(
        request, "_lists.html", _lists_context(session)
    )


@app.post("/tasks/{task_id}/done", response_class=HTMLResponse)
def complete_task(
    request: Request,
    task_id: int,
    session: Session = Depends(get_session),
):
    """Mark a task done. If it recurs, spawn the next occurrence (a fresh
    todo row) with its due date measured from today's completion.
    """
    task = session.get(Task, task_id)
    if task and task.status == Status.todo:
        completed = datetime.now(timezone.utc)
        task.status = Status.done
        task.completed_at = completed
        session.add(task)
        if task.recurrence != Recurrence.none:
            session.add(Task(
                title=task.title,
                description=task.description,
                priority=task.priority,
                area=task.area,
                recurrence=task.recurrence,
                due_date=_next_due(completed.date(), task.recurrence),
            ))
        session.commit()
    return templates.TemplateResponse(
        request, "_lists.html", _lists_context(session)
    )


@app.post("/tasks/{task_id}/reopen", response_class=HTMLResponse)
def reopen_task(
    request: Request,
    task_id: int,
    session: Session = Depends(get_session),
):
    """Move a finished task back to the active list."""
    task = session.get(Task, task_id)
    if task and task.status == Status.done:
        task.status = Status.todo
        task.completed_at = None
        session.add(task)
        session.commit()
    return templates.TemplateResponse(
        request, "_lists.html", _lists_context(session)
    )


@app.delete("/tasks/{task_id}", response_class=HTMLResponse)
def delete_task(
    request: Request,
    task_id: int,
    session: Session = Depends(get_session),
):
    """Remove a task entirely, then return the refreshed lists."""
    task = session.get(Task, task_id)
    if task:
        session.delete(task)
        session.commit()
    return templates.TemplateResponse(
        request, "_lists.html", _lists_context(session)
    )
