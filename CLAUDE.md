# choresapp

A small, LAN-only web app for tracking **household tasks & chores** — a
shared list anyone in the house can work from. Runs on the home server as a
rootless container and shows up as the **Tasks** tile on the hub
(`http://command.home.arpa`), alongside Pantry and Climate.

> **Current state: v1 built and deployed (2026-05-31).** Add / list /
> search / filter / complete / reopen / delete, one-off **and** recurring
> chores, priority + due dates with overdue highlighting, predefined areas,
> and a collapsible Done history. Server-rendered with HTMX. Running as a
> rootless Podman + systemd-user service on port 8001 with a daily backup
> timer (see `deploy/`). **One step left:** open the LAN firewall for port
> 8001 (a root step — see `deploy/README.md` §4) so other devices and the
> hub status dot can reach it; localhost already works. Keep this file
> current as things change.

## What it does

- **Add a task:** title, optional description, **priority** (high / medium /
  low), **area** (Kitchen, Cleaning, Yard, Bills, Pets, Errands, Maintenance,
  Other), optional **due date**, and **repeats** (one-off, daily, weekly,
  biweekly, monthly).
- **Shared list, no assignees** — anyone picks up anything (decided up front;
  see roadmap for a possible per-person option later).
- **Active list** sorts by due date (soonest first, undated last), then
  priority, then entry date. **Overdue** tasks are highlighted.
- **Complete** a task → it moves to the collapsible **Done** section
  (un-completable via *Reopen*). If it's a **recurring** chore, completing it
  spawns the next occurrence as a fresh task, due `recurrence` from the
  completion date (the chosen base — good for "every ~N days" chores).
- **Filter** the active list by area / priority and **search** by title. The
  Done section always shows recent history unfiltered.

## Stack

Mirrors `~/pantryapp/` deliberately — one proven pattern for every app on this
box. Revisit decisions, don't drift.

- **Backend: FastAPI** (Python 3.14).
- **Data: SQLite** via **SQLModel** (one class = table + validation). Single
  file (`chores.db`); a "backup" is copying one file.
- **Frontend: Jinja2 server-rendered templates + HTMX.** No JS framework, no
  bundler. The whole lists fragment (`_lists.html`) is one HTMX swap target
  (`#lists`) holding both the active list and the Done section, so any
  change keeps the two in sync without out-of-band swaps.
- **PWA:** web manifest + Apple meta tags so a phone / the kitchen iPad can
  "Add to Home Screen" and run fullscreen. **No service worker** (plain-HTTP
  LAN isn't a secure context; same call as pantryapp).
- **Runtime: rootless Podman container** managed by systemd (Quadlet), data on
  a mounted volume, daily SQLite backups. Serves LAN port **8001**.

## Style — the home-hub house style (NOT pantry's theme)

This app is styled to match the **home overview hub** (`~/caddy/`), per the
house style in `~/caddy/CLAUDE.md`:

- **Fonts** (self-hosted from `app/static/fonts/`, no Google Fonts):
  Bricolage Grotesque (headings) + Hanken Grotesk (body/UI).
- **Palette:** warm off-white / terracotta accent (`#e0653a`), light **and**
  dark via `prefers-color-scheme`. Priority/overdue use red/amber/green cues.
- Responsive: comfortable on a phone and on the wall-mounted kitchen iPad
  (tap targets ≥44px).

> Note: the **pantry** app currently uses an older dark-blue theme; the owner
> plans to bring it onto this house style too. The **Climate** monitor may keep
> its own distinct look (more specialized service). Keep choresapp on the house
> style above.

## Layout

- `app/main.py` — FastAPI app + all routes (`/`, `GET /health`,
  `GET/POST /tasks`, `POST /tasks/{id}/done`, `POST /tasks/{id}/reopen`,
  `DELETE /tasks/{id}`). Recurrence + sort helpers live here
  (`_next_due`, `_add_months`, `_active_sort_key`, `_lists_context`).
- `app/models.py` — SQLModel `Task` table + `Priority` / `Area` / `Status` /
  `Recurrence` enums. **Add or rename an Area here** and the form, filter
  chips, and meta all pick it up.
- `app/db.py` — SQLite engine (`CHORES_DB_PATH` env, default `chores.db`),
  `init_db()`, `get_session()` dependency.
- `app/templates/` — `base.html`, `index.html`, `_lists.html` (the fragment
  HTMX swaps into `#lists`; leading `_` = partial).
- `app/static/css/styles.css`, `app/static/js/htmx.min.js` (vendored — no CDN),
  `app/static/fonts/*.woff2` (self-hosted), `app/static/manifest.webmanifest`,
  `app/static/icons/` (`icon.svg` source + generated `icon-180/192/512.png`;
  regenerate with `rsvg-convert -w N -h N icon.svg -o icon-N.png`).
- `requirements.txt` — direct deps pinned (same set as pantryapp).
- `Containerfile` + `.containerignore` — production image.
- `deploy/` — Quadlet unit, backup script + systemd timer, deploy runbook.
- `IDEAS.md` — roadmap / friction log.

## Conventions

- **4-space indentation** everywhere.
- **One language front-to-back is Python**; reach for HTMX before hand-written
  JS.
- Keep tracked files free of personal info (so the repo is shareable).
- Git: this dir is its own repo. Branch → edit → commit → push only when asked;
  never merge unasked.

## How to run

**Dev (laptop / server shell):**

```bash
.venv/bin/pip install -r requirements.txt   # first time only
.venv/bin/uvicorn app.main:app --reload     # http://127.0.0.1:8000
```

`chores.db` is created automatically on first start (gitignored). Interactive
API browser at `/docs`.

**Server (deploy):** rootless Podman container via systemd (Quadlet), LAN port
8001, daily backups. Full runbook in [`deploy/README.md`](deploy/README.md).
The container sets `CHORES_DB_PATH=/data/chores.db` (mounted volume); dev leaves
it unset and uses `./chores.db`.

## Who it's for

Two everyday household users — one runs/deploys it, the other operates it by
touch (phone or the kitchen iPad). Every primary action must be obvious,
forgiving, and jargon-free, with big touch targets and readable type.
