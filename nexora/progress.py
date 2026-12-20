"""Pure progress maths: planned vs actual, task statuses, milestones, history.

No database and no Streamlit in here, so it is easy to test. The ORIGINAL plan is
only read; actual progress is always computed from task statuses.

Definitions
-----------
* A task has a *planned week* (from the AI plan, never changed) and a stored
  *status*: not_started | in_progress | completed | delayed.
* Effective status "as of week W": completed stays completed; an explicit
  ``delayed`` stays delayed; any other unfinished task whose planned week is
  before W is *overdue* and counts as delayed.
* Actual % = completed tasks / all tasks.
* Planned % (end of week W) = tasks planned in weeks <= W / all tasks.
  Planned % today = full earlier weeks + the elapsed share of the current week.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import schedule

STATUSES = ("not_started", "in_progress", "completed", "delayed")
LABELS = {"not_started": "Not started", "in_progress": "In progress",
          "completed": "Completed", "delayed": "Delayed"}


def current_week(start: date, today: date, weeks: int) -> int:
    """0 = not started yet, 1..weeks = running, weeks + 1 = past the end date."""
    if today < start:
        return 0
    if today > start + timedelta(days=7 * weeks - 1):
        return weeks + 1
    return (today - start).days // 7 + 1


def effective_status(task: dict, as_of_week: int) -> str:
    status = task["status"]
    if status in ("completed", "delayed"):
        return status
    if task["week"] < as_of_week:
        return "delayed"
    return status


def pct(done: int, total: int) -> int:
    return round(100 * done / total) if total else 0


def planned_cumulative(tasks: list, week: int) -> int:
    """Planned % at the END of ``week``."""
    return pct(sum(1 for t in tasks if t["week"] <= week), len(tasks))


def planned_today(tasks: list, start: date, today: date, weeks: int) -> int:
    cw = current_week(start, today, weeks)
    total = len(tasks)
    if cw <= 0 or not total:
        return 0
    if cw > weeks:
        return 100
    before = sum(1 for t in tasks if t["week"] < cw)
    this_week = sum(1 for t in tasks if t["week"] == cw)
    into = (today - start).days - 7 * (cw - 1)  # 0..6
    return round(100 * (before + this_week * (into + 1) / 7) / total)


def week_dates(start: date, week: int) -> tuple[date, date]:
    a = start + timedelta(days=7 * (week - 1))
    return a, a + timedelta(days=6)


def snapshot(tasks: list, week: int) -> dict:
    """Task-id lists by effective status as of ``week`` (stored in weekly reports)."""
    out = {"completed": [], "in_progress": [], "not_started": [], "delayed": []}
    for t in tasks:
        out[effective_status(t, week)].append(t["id"])
    return out


def analyze(plan: dict, tasks: list, reports: list, start: date, today: date) -> dict:
    """Everything the timeline / progress / dashboard views need for one project."""
    s = schedule.build(plan, start=start, today=today)
    weeks = s["weeks"]
    cw = current_week(start, today, weeks)
    total = len(tasks)

    eff = {t["id"]: effective_status(t, cw) for t in tasks}
    counts = {"completed": 0, "ongoing": 0, "upcoming": 0, "delayed": 0}
    for st_ in eff.values():
        counts[{"completed": "completed", "in_progress": "ongoing",
                "not_started": "upcoming", "delayed": "delayed"}[st_]] += 1

    actual = pct(counts["completed"], total)
    planned = planned_today(tasks, start, today, weeks)
    if not total:
        health = "empty"
    elif counts["completed"] == total:
        health = "completed"
    elif cw == 0 and counts["completed"] == 0:
        health = "not_started"
    elif actual - planned >= 5:
        health = "ahead"
    elif actual - planned >= -5:
        health = "on_track"
    else:
        health = "behind"

    # --- modules (phases): planned span from the AI plan, actual from tasks ---
    rows, seen_next = [], False
    for m in s["rows"]:
        mine = [t for t in tasks if m["start_week"] <= t["week"] <= m["end_week"]]
        n = len(mine) or m.get("tasks", 0)
        done = sum(1 for t in mine if t["status"] == "completed")
        late = sum(1 for t in mine if eff[t["id"]] == "delayed")
        started = any(eff[t["id"]] == "in_progress" for t in mine) or done > 0
        if mine and done == n:
            status = "complete"
        elif late:
            status = "delayed"
        elif started:
            status = "progress"
        elif not seen_next:
            status = "next"
        else:
            status = "scheduled"
        if status in ("progress", "next", "delayed"):
            seen_next = True
        rows.append({**m, "tasks": n, "done": done, "delayed": late,
                     "status": status, "pct": pct(done, n)})

    # --- milestones: reached when every task up to the module's end is complete ---
    miles, marked = [], False
    for i, ms in enumerate(plan.get("milestones", [])):
        row = rows[min(ms["module_index"], len(rows) - 1)]
        due = [t for t in tasks if t["week"] <= row["end_week"]]
        finished = bool(due) and all(t["status"] == "completed" for t in due)
        if finished:
            status = "Completed"
        elif row["deadline"] < today:
            status = "Delayed"
        elif not marked:
            status, marked = "Upcoming", True
        else:
            status = "Scheduled"
        miles.append({"name": ms["name"], "date": row["deadline"], "label": s_label(row["deadline"]),
                      "status": status, "code": f"M{i + 1:02d}"})

    pending = [m for m in miles if m["status"] != "Completed"]
    nxt = pending[0] if pending else (miles[-1] if miles else None)
    nm = nxt["name"] if nxt else ""
    if nxt and nxt["status"] != "Completed":
        nm = nm if ("launch" in nm.lower() or nm.lower().endswith("ready")) else f"{nm} ready"

    history = [{"week": r["week"], "planned_pct": r["planned_pct"], "actual_pct": r["actual_pct"],
                "submitted_at": r["submitted_at"], "revision": r["revision"]}
               for r in sorted(reports, key=lambda r: r["week"])]

    s.update({
        "rows": rows, "milestones": miles, "total_tasks": total, "done_tasks": counts["completed"],
        "pct": actual, "planned_pct": planned, "actual_pct": actual, "health": health,
        "counts": counts, "current_week": cw, "effective": eff, "history": history,
        "reports_submitted": len(reports),
        "next_label": s_label(nxt["date"]) if nxt else "—", "next_desc": nm,
        "demo": False, "snapshot_text": f"Updated {s['today']:%B} {s['today'].day}, {s['today'].year}",
    })
    return s


def s_label(d: date) -> str:
    return f"{d:%b} {d.day}"


HEALTH_TEXT = {
    "empty": "No tasks",
    "not_started": "Not started yet",
    "ahead": "Ahead of plan",
    "on_track": "On track",
    "behind": "Behind plan",
    "completed": "Completed",
}
