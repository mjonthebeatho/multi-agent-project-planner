"""Permanent, per-user project storage (SQLite) with versioned migrations.

* Uses the SAME database file as the login system (``auth.DB_PATH``), so
  ``projects.owner_id`` is a real foreign key to ``users.id``.
* Every public function takes ``user_id`` first and enforces ownership IN THE
  SQL (``WHERE ... owner_id = ?``). A project that does not exist and a project
  that belongs to someone else are indistinguishable: both raise ``NotFound``.
* The original AI plan (``project_plans``) and the planned part of every task
  (week, text, member) are immutable (database triggers). Only task *status* and
  weekly reports change.
* Migrations are numbered, recorded in ``schema_migrations``, run in a
  transaction, are repeatable, and the database is backed up first.

No Streamlit in here.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

from . import auth, progress, schedule

STATUSES = progress.STATUSES
MAX_TEXT = 5000


class StoreError(Exception):
    pass


class NotFound(StoreError):
    """Missing OR not owned by the caller (deliberately indistinguishable)."""


class Conflict(StoreError):
    pass


class InvalidInput(StoreError):
    pass


# --------------------------------------------------------------------------
# Migrations
# --------------------------------------------------------------------------
_V1 = [
    """CREATE TABLE projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        project_type TEXT NOT NULL DEFAULT '',
        team_size INTEGER,
        duration_weeks INTEGER NOT NULL CHECK (duration_weeks BETWEEN 1 AND 52),
        skill_level TEXT,
        status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed')),
        source TEXT NOT NULL DEFAULT 'live',
        start_date TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""",
    "CREATE INDEX idx_projects_owner ON projects(owner_id, created_at)",
    """CREATE TABLE project_plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        version INTEGER NOT NULL DEFAULT 1,
        plan_json TEXT NOT NULL,
        architecture_md TEXT,
        project_plan_md TEXT,
        tech_stack_json TEXT,
        schema_json TEXT,
        modules_json TEXT,
        milestones_json TEXT,
        weekly_json TEXT,
        validation_json TEXT,
        created_at TEXT NOT NULL,
        UNIQUE (project_id, version)
    )""",
    """CREATE TRIGGER project_plans_immutable BEFORE UPDATE ON project_plans
       BEGIN SELECT RAISE(ABORT, 'the original AI plan is immutable'); END""",
    """CREATE TABLE tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        week INTEGER NOT NULL,
        position INTEGER NOT NULL,
        text TEXT NOT NULL,
        member INTEGER,
        role TEXT,
        phase TEXT,
        source TEXT NOT NULL DEFAULT 'model',
        status TEXT NOT NULL DEFAULT 'not_started'
            CHECK (status IN ('not_started', 'in_progress', 'completed', 'delayed')),
        completed_week INTEGER,
        updated_at TEXT NOT NULL,
        UNIQUE (project_id, week, position)
    )""",
    "CREATE INDEX idx_tasks_project ON tasks(project_id, week)",
    """CREATE TRIGGER tasks_planned_fields_immutable
       BEFORE UPDATE OF project_id, week, position, text, member, role, phase ON tasks
       BEGIN SELECT RAISE(ABORT, 'the planned part of a task is immutable'); END""",
    """CREATE TABLE weekly_updates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        week INTEGER NOT NULL,
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        submitted_at TEXT NOT NULL,
        submitted_by INTEGER NOT NULL REFERENCES users(id),
        completed_json TEXT NOT NULL,
        in_progress_json TEXT NOT NULL,
        not_started_json TEXT NOT NULL,
        delayed_json TEXT NOT NULL,
        challenges TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        next_goals TEXT NOT NULL DEFAULT '',
        planned_pct INTEGER NOT NULL,
        actual_pct INTEGER NOT NULL,
        revision INTEGER NOT NULL DEFAULT 1,
        UNIQUE (project_id, week)
    )""",
    """CREATE TABLE weekly_update_revisions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        update_id INTEGER NOT NULL REFERENCES weekly_updates(id) ON DELETE CASCADE,
        revision INTEGER NOT NULL,
        snapshot_json TEXT NOT NULL,
        replaced_at TEXT NOT NULL
    )""",
]

MIGRATIONS = [(1, "projects, plans, tasks, weekly updates", _V1)]

_ready: set[str] = set()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(auth.DB_PATH, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def _tx(conn: sqlite3.Connection):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


@contextmanager
def _db():
    ensure_ready()
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def backup_database(label: str = "pre-migration") -> Path | None:
    """Consistent copy of the database into ``<db folder>/backups/``."""
    src_path = Path(auth.DB_PATH)
    if not src_path.exists():
        return None
    folder = src_path.parent / "backups"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    target = folder / f"{src_path.name}.{stamp}.{label}.bak"
    src = sqlite3.connect(src_path)
    try:
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    return target


def migrate() -> list[int]:
    """Apply pending migrations; returns the versions applied (empty if up to date)."""
    auth.initialize_database()  # makes sure ``users`` exists (never alters it)
    conn = connect()
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)""")
        done = {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
        pending = [m for m in MIGRATIONS if m[0] not in done]
        if not pending:
            return []
        has_data = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0 or bool(done)
    finally:
        conn.close()

    if has_data:
        backup_database()

    applied = []
    conn = connect()
    try:
        for version, name, statements in pending:
            with _tx(conn):
                for sql in statements:
                    conn.execute(sql)
                conn.execute("INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                             (version, name, _now()))
            applied.append(version)
    finally:
        conn.close()
    return applied


def ensure_ready() -> None:
    key = str(Path(auth.DB_PATH).resolve())
    if key in _ready and Path(key).exists():
        return
    migrate()
    _ready.add(key)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _project_row(conn, user_id: int, project_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM projects WHERE id = ? AND owner_id = ?",
                       (project_id, user_id)).fetchone()
    if row is None:
        raise NotFound("Project not found.")
    return row


def _text(value, name: str) -> str:
    value = (value or "").strip()
    if len(value) > MAX_TEXT:
        raise InvalidInput(f"{name} is too long (max {MAX_TEXT} characters).")
    return value


def _iso(d: date | str) -> str:
    if isinstance(d, date):
        return d.isoformat()
    try:
        return date.fromisoformat(str(d)).isoformat()
    except ValueError as exc:
        raise InvalidInput("Invalid date.") from exc


def tasks_from_plan(plan: dict) -> list[dict]:
    """Task rows for a plan. Real plans carry ``weekly``; the dev-only demo plan
    only has per-module counts, so tasks are spread over each module's weeks."""
    rows = []
    if plan.get("weekly"):
        for w in plan["weekly"]:
            for pos, t in enumerate(w["tasks"]):
                rows.append({"week": w["week"], "position": pos, "text": t["text"],
                             "member": t.get("member"), "role": t.get("role"),
                             "phase": w.get("phase"), "source": t.get("source", "model")})
        return rows
    for m in plan.get("modules", []):
        span = list(range(m["start_week"], m["end_week"] + 1))
        for i in range(m.get("tasks", 0)):
            week = span[i * len(span) // max(m.get("tasks", 1), 1)]
            rows.append({"week": week, "position": len([r for r in rows if r["week"] == week]),
                         "text": f"{m['name']} — task {i + 1}", "member": None, "role": None,
                         "phase": m["name"], "source": "demo"})
    return rows


def _sync_status(conn, project_id: int) -> None:
    total, done = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(status = 'completed'), 0) FROM tasks WHERE project_id = ?",
        (project_id,)).fetchone()
    status = "completed" if total and done == total else "active"
    conn.execute("UPDATE projects SET status = ?, updated_at = ? WHERE id = ?",
                 (status, _now(), project_id))


def _task_dicts(conn, project_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM tasks WHERE project_id = ? ORDER BY week, position", (project_id,))]


def _apply_statuses(conn, project_id: int, changes: dict, week: int) -> int:
    changes = {int(k): v for k, v in (changes or {}).items()}
    for status in changes.values():
        if status not in STATUSES:
            raise InvalidInput(f"Invalid task status: {status!r}")
    if not changes:
        return 0
    known = {r["id"]: r for r in conn.execute(
        "SELECT id, status, completed_week FROM tasks WHERE project_id = ?", (project_id,))}
    unknown = [i for i in changes if i not in known]
    if unknown:
        raise NotFound("Task not found.")
    n, now = 0, _now()
    for task_id, status in changes.items():
        old = known[task_id]
        if old["status"] == status:
            continue
        if status == "completed":
            done_week = week
        else:
            done_week = None
        conn.execute("UPDATE tasks SET status = ?, completed_week = ?, updated_at = ? "
                     "WHERE id = ? AND project_id = ?", (status, done_week, now, task_id, project_id))
        n += 1
    return n


def _project_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["start_date"] = date.fromisoformat(d["start_date"])
    return d


# --------------------------------------------------------------------------
# projects
# --------------------------------------------------------------------------
def create_project(user_id: int, brief: dict, plan: dict, start_date: date | None = None,
                   today: date | None = None) -> int:
    """Save a generated project (brief + the full original plan + its tasks)."""
    weeks = int(plan["weeks"])
    start = start_date or schedule.next_monday(today or date.today())
    tasks = tasks_from_plan(plan)
    now = _now()
    val = plan.get("validation") or {}
    md = plan.get("markdown") or {}
    with _db() as conn:
        try:
            with _tx(conn):
                cur = conn.execute(
                    """INSERT INTO projects (owner_id, title, description, project_type, team_size,
                       duration_weeks, skill_level, source, start_date, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, brief.get("title") or plan["title"], brief.get("description", ""),
                     brief.get("project_type", ""), brief.get("team_size"), weeks,
                     brief.get("skill_level"), plan.get("source", "live"), _iso(start), now, now))
                pid = cur.lastrowid
                conn.execute(
                    """INSERT INTO project_plans (project_id, version, plan_json, architecture_md,
                       project_plan_md, tech_stack_json, schema_json, modules_json, milestones_json,
                       weekly_json, validation_json, created_at)
                       VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (pid, json.dumps(plan, ensure_ascii=False), md.get("architecture"),
                     md.get("project_plan"),
                     json.dumps(plan.get("tech_stack", []), ensure_ascii=False),
                     json.dumps(plan.get("schema", []), ensure_ascii=False),
                     json.dumps(plan.get("modules", []), ensure_ascii=False),
                     json.dumps(plan.get("milestones", []), ensure_ascii=False),
                     json.dumps(plan.get("weekly", []), ensure_ascii=False),
                     json.dumps(val, ensure_ascii=False), now))
                conn.executemany(
                    """INSERT INTO tasks (project_id, week, position, text, member, role, phase, source,
                       updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    [(pid, t["week"], t["position"], t["text"], t["member"], t["role"], t["phase"],
                      t["source"], now) for t in tasks])
        except sqlite3.IntegrityError as exc:
            raise NotFound("Account not found.") from exc
    return pid


def list_projects(user_id: int) -> list[dict]:
    """The user's projects, newest first, with task totals."""
    with _db() as conn:
        rows = conn.execute(
            """SELECT p.*, COUNT(t.id) AS total_tasks,
                      COALESCE(SUM(t.status = 'completed'), 0) AS completed_tasks,
                      (SELECT COUNT(*) FROM project_plans pp WHERE pp.project_id = p.id) AS plans
               FROM projects p LEFT JOIN tasks t ON t.project_id = p.id
               WHERE p.owner_id = ? GROUP BY p.id ORDER BY p.created_at DESC, p.id DESC""",
            (user_id,)).fetchall()
    out = []
    for r in rows:
        d = _project_dict(r)
        d["pct"] = progress.pct(d["completed_tasks"], d["total_tasks"])
        out.append(d)
    return out


def get_project(user_id: int, project_id: int) -> dict:
    with _db() as conn:
        return _project_dict(_project_row(conn, user_id, project_id))


def get_plan(user_id: int, project_id: int) -> dict:
    """The ORIGINAL AI-generated plan exactly as it was saved."""
    with _db() as conn:
        _project_row(conn, user_id, project_id)
        row = conn.execute("SELECT plan_json FROM project_plans WHERE project_id = ? "
                           "ORDER BY version LIMIT 1", (project_id,)).fetchone()
    return json.loads(row["plan_json"])


def get_tasks(user_id: int, project_id: int) -> list[dict]:
    with _db() as conn:
        _project_row(conn, user_id, project_id)
        return _task_dicts(conn, project_id)


def update_project(user_id: int, project_id: int, title: str | None = None,
                   description: str | None = None, start_date: date | str | None = None) -> None:
    """Rename / re-describe / move the calendar start. Never touches the plan or tasks."""
    sets, args = [], []
    if title is not None:
        title = title.strip()
        if not title or len(title) > 200:
            raise InvalidInput("Title must be 1-200 characters.")
        sets.append("title = ?"); args.append(title)
    if description is not None:
        sets.append("description = ?"); args.append(_text(description, "Description"))
    if start_date is not None:
        sets.append("start_date = ?"); args.append(_iso(start_date))
    if not sets:
        return
    with _db() as conn, _tx(conn):
        _project_row(conn, user_id, project_id)
        conn.execute(f"UPDATE projects SET {', '.join(sets)}, updated_at = ? "
                     "WHERE id = ? AND owner_id = ?", (*args, _now(), project_id, user_id))


def delete_project(user_id: int, project_id: int) -> None:
    with _db() as conn, _tx(conn):
        _project_row(conn, user_id, project_id)
        conn.execute("DELETE FROM projects WHERE id = ? AND owner_id = ?", (project_id, user_id))


# --------------------------------------------------------------------------
# task statuses and weekly reports
# --------------------------------------------------------------------------
def set_task_statuses(user_id: int, project_id: int, changes: dict, week: int | None = None,
                      today: date | None = None) -> int:
    """Save task status changes (``{task_id: status}``). Returns how many changed."""
    with _db() as conn, _tx(conn):
        p = _project_dict(_project_row(conn, user_id, project_id))
        if week is None:
            week = max(1, min(progress.current_week(p["start_date"], today or date.today(),
                                                    p["duration_weeks"]), p["duration_weeks"]))
        n = _apply_statuses(conn, project_id, changes, week)
        _sync_status(conn, project_id)
    return n


def _report(row: sqlite3.Row) -> dict:
    d = dict(row)
    for key in ("completed", "in_progress", "not_started", "delayed"):
        d[key] = json.loads(d.pop(f"{key}_json"))
    return d


def get_weekly_update(user_id: int, project_id: int, week: int) -> dict | None:
    with _db() as conn:
        _project_row(conn, user_id, project_id)
        row = conn.execute("SELECT * FROM weekly_updates WHERE project_id = ? AND week = ?",
                           (project_id, week)).fetchone()
    return _report(row) if row else None


def list_weekly_updates(user_id: int, project_id: int) -> list[dict]:
    """Report history, newest week first."""
    with _db() as conn:
        _project_row(conn, user_id, project_id)
        rows = conn.execute("SELECT * FROM weekly_updates WHERE project_id = ? ORDER BY week DESC",
                            (project_id,)).fetchall()
    return [_report(r) for r in rows]


def list_report_revisions(user_id: int, project_id: int, week: int) -> list[dict]:
    with _db() as conn:
        _project_row(conn, user_id, project_id)
        rows = conn.execute(
            """SELECT r.revision, r.snapshot_json, r.replaced_at FROM weekly_update_revisions r
               JOIN weekly_updates u ON u.id = r.update_id
               WHERE u.project_id = ? AND u.week = ? ORDER BY r.revision""",
            (project_id, week)).fetchall()
    return [{"revision": r["revision"], "replaced_at": r["replaced_at"],
             "snapshot": json.loads(r["snapshot_json"])} for r in rows]


def submit_weekly_update(user_id: int, project_id: int, week: int, statuses: dict | None = None,
                         challenges: str = "", notes: str = "", next_goals: str = "",
                         today: date | None = None, revise: bool = False) -> dict:
    """One report per project per week (only the owner / team lead can submit).

    Saves the task statuses and the report in ONE transaction. A second submission
    for the same week is a ``Conflict`` unless ``revise=True``, which keeps the
    earlier version in ``weekly_update_revisions`` and bumps ``revision``.
    """
    challenges = _text(challenges, "Challenges")
    notes = _text(notes, "Notes")
    next_goals = _text(next_goals, "Next week's goals")
    today = today or date.today()
    with _db() as conn, _tx(conn):
        p = _project_dict(_project_row(conn, user_id, project_id))
        if not isinstance(week, int) or not 1 <= week <= p["duration_weeks"]:
            raise InvalidInput(f"Week must be between 1 and {p['duration_weeks']}.")
        existing = conn.execute("SELECT * FROM weekly_updates WHERE project_id = ? AND week = ?",
                                (project_id, week)).fetchone()
        if existing and not revise:
            raise Conflict(f"A report for week {week} already exists. Revise it instead.")
        if revise and not existing:
            raise InvalidInput(f"There is no report for week {week} to revise.")

        _apply_statuses(conn, project_id, statuses or {}, week)
        _sync_status(conn, project_id)
        tasks = _task_dicts(conn, project_id)
        snap = progress.snapshot(tasks, week)
        planned = progress.planned_cumulative(tasks, week)
        actual = progress.pct(len(snap["completed"]), len(tasks))
        a, b = progress.week_dates(p["start_date"], week)
        values = (a.isoformat(), b.isoformat(), today.isoformat(), user_id,
                  json.dumps(snap["completed"]), json.dumps(snap["in_progress"]),
                  json.dumps(snap["not_started"]), json.dumps(snap["delayed"]),
                  challenges, notes, next_goals, planned, actual)
        if existing:
            conn.execute("INSERT INTO weekly_update_revisions (update_id, revision, snapshot_json, replaced_at) "
                         "VALUES (?, ?, ?, ?)",
                         (existing["id"], existing["revision"],
                          json.dumps(dict(existing), ensure_ascii=False), _now()))
            conn.execute(
                """UPDATE weekly_updates SET period_start = ?, period_end = ?, submitted_at = ?,
                   submitted_by = ?, completed_json = ?, in_progress_json = ?, not_started_json = ?,
                   delayed_json = ?, challenges = ?, notes = ?, next_goals = ?, planned_pct = ?,
                   actual_pct = ?, revision = revision + 1 WHERE id = ?""",
                (*values, existing["id"]))
        else:
            conn.execute(
                """INSERT INTO weekly_updates (project_id, week, period_start, period_end, submitted_at,
                   submitted_by, completed_json, in_progress_json, not_started_json, delayed_json,
                   challenges, notes, next_goals, planned_pct, actual_pct)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (project_id, week, *values))
        row = conn.execute("SELECT * FROM weekly_updates WHERE project_id = ? AND week = ?",
                           (project_id, week)).fetchone()
    return _report(row)
