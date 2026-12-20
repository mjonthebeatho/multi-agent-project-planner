"""Turns a plan's week ranges into dates, statuses and milestone info."""
from __future__ import annotations

from datetime import date, timedelta

from . import data


def _d(d: date) -> str:
    return f"{d:%b} {d.day}"


def _long(d: date) -> str:
    return f"{d:%B} {d.day}"


def next_monday(today: date) -> date:
    """The next Monday, or today if today is Monday (default project start)."""
    return today + timedelta(days=(7 - today.weekday()) % 7)


def build(plan: dict, start: date | None = None, today: date | None = None) -> dict:
    """Dates for a plan. ``start``/``today`` are given for saved projects, so the
    calendar is anchored to the stored start date instead of "next Monday"."""
    demo = bool(plan.get("snapshot")) and start is None and today is None
    if demo:
        start, today = data.DEMO_START, data.DEMO_TODAY
    else:
        today = today or date.today()
        start = start or next_monday(today)
    weeks = plan.get("weeks", 6)
    end = start + timedelta(days=7 * weeks - 1)

    week_cols = []
    for w in range(1, weeks + 1):
        a = start + timedelta(days=7 * (w - 1))
        b = a + timedelta(days=6)
        rng = f"{_d(a)}–{b.day}" if a.month == b.month else f"{_d(a)}–{_d(b)}"
        week_cols.append({"n": w, "label": f"WEEK {w:02d}", "range": rng, "current": a <= today <= b})

    rows, seen_next = [], False
    for m in plan["modules"]:
        tasks, done = m.get("tasks", 4), m.get("done", 0)
        deadline = start + timedelta(days=7 * m["end_week"] - 1)
        if done >= tasks:
            status, pct = "complete", 100
        elif done > 0:
            status, pct = "progress", round(100 * done / tasks)
            seen_next = True
        elif not seen_next:
            status, pct, seen_next = "next", 0, True
        else:
            status, pct = "scheduled", 0
        rows.append({**m, "deadline": deadline, "deadline_label": _d(deadline), "status": status, "pct": pct})

    total = sum(r.get("tasks", 4) for r in rows)
    done_total = sum(r.get("done", 0) for r in rows)

    miles, upcoming_marked = [], False
    for i, ms in enumerate(plan.get("milestones", [])):
        dl = rows[min(ms["module_index"], len(rows) - 1)]["deadline"]
        if dl <= today:
            st_ = "Completed"
        elif not upcoming_marked:
            st_, upcoming_marked = "Upcoming", True
        else:
            st_ = "Scheduled"
        miles.append({"name": ms["name"], "date": dl, "label": _d(dl).upper(), "status": st_, "code": f"M{i + 1:02d}"})

    nxt = next((m for m in miles if m["date"] >= today), miles[-1] if miles else None)
    nm = nxt["name"] if nxt else ""
    nm = nm if ("launch" in nm.lower() or nm.lower().endswith("ready")) else f"{nm} ready"

    frac = None
    if start <= today <= end:
        frac = ((today - start).days) / (7 * weeks)

    return {
        "start": start, "end": end, "today": today, "demo": demo, "weeks": weeks, "week_cols": week_cols,
        "rows": rows, "milestones": miles, "total_tasks": total, "done_tasks": done_total,
        "pct": round(100 * done_total / total) if total else 0,
        "next_label": _d(nxt["date"]) if nxt else "—", "next_desc": nm,
        "launch_label": _d(end), "today_frac": frac,
        "range_text": f"{_long(start)} – {_long(end)}, {end.year}",
        "snapshot_text": (f"Demo snapshot · {_long(today)}, {today.year}" if demo else f"Updated {_long(today)}, {today.year}"),
    }
