"""Read-side helpers that combine the store with the progress maths."""
from __future__ import annotations

from datetime import date

from . import progress, store


def load(user_id: int, project_id: int, today: date | None = None) -> dict:
    """Project + ORIGINAL plan + tasks + reports + analysis (ownership enforced by the store)."""
    today = today or date.today()
    project = store.get_project(user_id, project_id)
    plan = store.get_plan(user_id, project_id)
    tasks = store.get_tasks(user_id, project_id)
    reports = store.list_weekly_updates(user_id, project_id)
    analysis = progress.analyze(plan, tasks, reports, project["start_date"], today)
    return {"project": project, "plan": plan, "tasks": tasks, "reports": reports, "analysis": analysis}


def kind(project: dict) -> tuple[str, str]:
    """(status label, style key) used by the dashboard / project list."""
    if project["status"] == "completed":
        return "Completed", "done"
    if project["completed_tasks"] > 0:
        return "In progress", "progress"
    return "Plan ready", "ready"


def summary(user_id: int, today: date | None = None) -> dict:
    """Numbers for the dashboard and sidebar, from the user's saved projects only."""
    today = today or date.today()
    projects = store.list_projects(user_id)
    total_tasks = sum(p["total_tasks"] for p in projects)
    done_tasks = sum(p["completed_tasks"] for p in projects)
    active = [p for p in projects if p["status"] == "active"]

    upcoming = []
    for p in active:
        try:
            a = load(user_id, p["id"], today)["analysis"]
        except store.StoreError:
            continue
        for m in a["milestones"]:
            if m["status"] != "Completed":
                upcoming.append({**m, "project": p["title"], "project_id": p["id"]})
    upcoming.sort(key=lambda m: (m["date"], m["project_id"]))

    return {
        "projects": projects,
        "total": len(projects),
        "active": len(active),
        "completed": len(projects) - len(active),
        "plans": sum(p["plans"] for p in projects),
        "total_tasks": total_tasks,
        "done_tasks": done_tasks,
        "overall_pct": progress.pct(done_tasks, total_tasks),
        "recent": projects[:3],
        "upcoming": upcoming[:5],
        "upcoming_count": len(upcoming),
    }
