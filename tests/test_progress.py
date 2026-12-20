"""Timeline maths: planned vs actual, delayed tasks, milestones, history."""

from datetime import date, timedelta

import pytest

from nexora import portfolio, progress, store
from tests.helpers import START, make_plan


def task(week, status="not_started", i=[0]):
    i[0] += 1
    return {"id": i[0], "week": week, "status": status}


def test_current_week_boundaries():
    assert progress.current_week(START, START - timedelta(days=1), 6) == 0
    assert progress.current_week(START, START, 6) == 1
    assert progress.current_week(START, START + timedelta(days=6), 6) == 1
    assert progress.current_week(START, START + timedelta(days=7), 6) == 2
    assert progress.current_week(START, START + timedelta(days=41), 6) == 6
    assert progress.current_week(START, START + timedelta(days=42), 6) == 7


def test_effective_status_marks_overdue_as_delayed():
    assert progress.effective_status(task(2), 2) == "not_started"
    assert progress.effective_status(task(2), 3) == "delayed"
    assert progress.effective_status(task(2, "in_progress"), 3) == "delayed"
    assert progress.effective_status(task(2, "completed"), 9) == "completed"
    assert progress.effective_status(task(5, "delayed"), 1) == "delayed"
    assert progress.effective_status(task(2), 0) == "not_started"  # project not started


def test_planned_progress_follows_the_original_schedule():
    tasks = [task(w) for w in (1, 1, 2, 2)]
    assert progress.planned_cumulative(tasks, 1) == 50 and progress.planned_cumulative(tasks, 2) == 100
    assert progress.planned_today(tasks, START, START - timedelta(days=3), 2) == 0
    assert progress.planned_today(tasks, START, START + timedelta(days=6), 2) == 50   # end of week 1
    assert progress.planned_today(tasks, START, START + timedelta(days=7), 2) == 57   # 2 + 2/7 of 2
    assert progress.planned_today(tasks, START, START + timedelta(days=30), 2) == 100
    assert progress.planned_today([], START, START, 2) == 0


@pytest.fixture
def loaded(users, fake_llm):
    brief, plan = make_plan(fake_llm)
    uid = users["a"]["id"]
    pid = store.create_project(uid, brief, plan, start_date=START)
    return uid, pid, plan


def view(uid, pid, today):
    return portfolio.load(uid, pid, today)["analysis"]


def test_actual_completion_comes_from_task_statuses(loaded):
    uid, pid, _ = loaded
    a = view(uid, pid, START - timedelta(days=2))
    assert (a["actual_pct"], a["planned_pct"], a["health"]) == (0, 0, "not_started")
    total = a["total_tasks"]
    tasks = store.get_tasks(uid, pid)
    done = tasks[:total // 2]
    store.set_task_statuses(uid, pid, {t["id"]: "completed" for t in done}, week=1)
    a = view(uid, pid, START)
    assert a["done_tasks"] == len(done) and a["actual_pct"] == round(100 * len(done) / total) == a["pct"]
    assert a["counts"]["completed"] == len(done)
    assert sum(a["counts"].values()) == total


def test_behind_ahead_on_track_and_completed(loaded):
    uid, pid, _ = loaded
    tasks = store.get_tasks(uid, pid)
    end_wk3 = START + timedelta(days=20)
    behind = view(uid, pid, end_wk3)
    assert behind["health"] == "behind" and behind["counts"]["delayed"] > 0 and behind["current_week"] == 3
    due = [t for t in tasks if t["week"] <= 3]
    store.set_task_statuses(uid, pid, {t["id"]: "completed" for t in due}, week=3)
    assert view(uid, pid, end_wk3)["health"] in ("on_track", "ahead")
    assert view(uid, pid, end_wk3)["counts"]["delayed"] == 0
    store.set_task_statuses(uid, pid, {t["id"]: "completed" for t in tasks}, week=6)
    a = view(uid, pid, START + timedelta(days=60))
    assert a["health"] == "completed" and a["actual_pct"] == 100
    assert all(r["status"] == "complete" for r in a["rows"])
    assert all(m["status"] == "Completed" for m in a["milestones"])


def test_delayed_tasks_after_the_deadline_and_explicit_delay(loaded):
    uid, pid, _ = loaded
    t = store.get_tasks(uid, pid)[-1]  # a late-week task
    store.set_task_statuses(uid, pid, {t["id"]: "delayed"}, week=1)
    a = view(uid, pid, START)
    assert a["effective"][t["id"]] == "delayed" and a["counts"]["delayed"] == 1
    a = view(uid, pid, START + timedelta(days=100))
    assert a["counts"]["delayed"] == a["total_tasks"] and a["counts"]["upcoming"] == 0


def test_modules_keep_the_planned_weeks_and_show_actual_progress(loaded):
    uid, pid, plan = loaded
    tasks = store.get_tasks(uid, pid)
    first = plan["modules"][0]
    mine = [t for t in tasks if first["start_week"] <= t["week"] <= first["end_week"]]
    store.set_task_statuses(uid, pid, {t["id"]: "completed" for t in mine}, week=1)
    a = view(uid, pid, START + timedelta(days=8))
    row = a["rows"][0]
    assert (row["start_week"], row["end_week"]) == (first["start_week"], first["end_week"])
    assert row["status"] == "complete" and row["pct"] == 100 and row["done"] == len(mine)
    assert [(r["name"], r["start_week"], r["end_week"]) for r in a["rows"]] == \
           [(m["name"], m["start_week"], m["end_week"]) for m in plan["modules"]]
    assert a["rows"][1]["status"] in ("progress", "next", "delayed", "scheduled")
    assert sum(r["tasks"] for r in a["rows"]) == a["total_tasks"]


def test_milestone_status_follows_actual_completion(loaded):
    uid, pid, plan = loaded
    a = view(uid, pid, START)
    assert [m["status"] for m in a["milestones"]][0] == "Upcoming"
    a = view(uid, pid, START + timedelta(days=21))
    assert a["milestones"][0]["status"] == "Delayed"  # deadline passed, tasks unfinished
    first_end = plan["modules"][plan["milestones"][0]["module_index"]]["end_week"]
    tasks = store.get_tasks(uid, pid)
    store.set_task_statuses(uid, pid, {t["id"]: "completed" for t in tasks if t["week"] <= first_end}, week=first_end)
    a = view(uid, pid, START + timedelta(days=21))
    assert a["milestones"][0]["status"] == "Completed"
    assert a["next_desc"] and a["next_label"] != "—"


def test_history_lists_weekly_snapshots(loaded):
    uid, pid, _ = loaded
    tasks = store.get_tasks(uid, pid)
    store.submit_weekly_update(uid, pid, 1, {t["id"]: "completed" for t in tasks if t["week"] == 1}, "", "", "",
                               today=START + timedelta(days=6))
    store.submit_weekly_update(uid, pid, 2, {}, "", "", "", today=START + timedelta(days=13))
    a = view(uid, pid, START + timedelta(days=14))
    assert [(h["week"]) for h in a["history"]] == [1, 2]
    assert a["history"][0]["actual_pct"] == a["history"][0]["planned_pct"] > 0
    assert a["history"][1]["actual_pct"] < a["history"][1]["planned_pct"]
    assert a["reports_submitted"] == 2


def test_analysis_does_not_modify_stored_plan_or_tasks(loaded):
    uid, pid, plan = loaded
    before = store.get_tasks(uid, pid)
    view(uid, pid, START + timedelta(days=100))
    assert store.get_tasks(uid, pid) == before
    assert all(m["done"] == 0 for m in store.get_plan(uid, pid)["modules"])
