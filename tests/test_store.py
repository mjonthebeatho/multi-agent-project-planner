"""Permanent storage, ownership, migrations (temp database only)."""

import json
import sqlite3
from datetime import date

import pytest

from nexora import auth, store
from tests.helpers import START, make_plan


@pytest.fixture
def plan_a(fake_llm):
    return make_plan(fake_llm)


@pytest.fixture
def pid(users, plan_a):
    brief, plan = plan_a
    return store.create_project(users["a"]["id"], brief, plan, start_date=START)


# ------------------------------------------------------------------ migrations
def test_fresh_database_gets_all_tables_and_is_idempotent(db):
    assert store.migrate() == [1]
    assert store.migrate() == []
    names = {r[0] for r in sqlite3.connect(auth.DB_PATH).execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "projects", "project_plans", "tasks", "weekly_updates", "weekly_update_revisions",
            "schema_migrations"} <= names
    assert not (db / "backups").exists()  # nothing to protect in an empty database


def test_migration_keeps_existing_accounts_and_backs_up_first(db):
    auth.register_user("Ada", "ada@example.com", "password-one")
    before = sqlite3.connect(auth.DB_PATH).execute("SELECT id, name, email, salt, password_hash FROM users").fetchall()
    assert store.migrate() == [1]
    after = sqlite3.connect(auth.DB_PATH).execute("SELECT id, name, email, salt, password_hash FROM users").fetchall()
    assert before == after
    assert auth.authenticate_user("ada@example.com", "password-one")
    backups = list((db / "backups").glob("*.bak"))
    assert len(backups) == 1
    # the backup is the OLD schema with the user, and has no project tables
    old = sqlite3.connect(backups[0])
    assert old.execute("SELECT email FROM users").fetchall() == [("ada@example.com",)]
    assert old.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'projects'").fetchone()[0] == 0


def test_rerunning_migrations_creates_no_more_backups(db):
    auth.register_user("Ada", "ada@example.com", "password-one")
    store.migrate()
    store.migrate()
    store._ready.clear()
    store.ensure_ready()
    assert len(list((db / "backups").glob("*.bak"))) == 1


def test_failed_migration_rolls_back(db, monkeypatch):
    bad = [(1, "bad", ["CREATE TABLE ok_table (id INTEGER)", "THIS IS NOT SQL"])]
    monkeypatch.setattr(store, "MIGRATIONS", bad)
    with pytest.raises(sqlite3.Error):
        store.migrate()
    conn = sqlite3.connect(auth.DB_PATH)
    assert conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'ok_table'").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 0


# ------------------------------------------------------------------ persistence
def test_project_is_saved_with_brief_plan_and_tasks(users, plan_a, pid):
    brief, plan = plan_a
    uid = users["a"]["id"]
    p = store.get_project(uid, pid)
    assert (p["title"], p["project_type"], p["team_size"], p["duration_weeks"], p["skill_level"]) == \
           ("Orbit", "Web application", 4, 6, "Beginner")
    assert p["owner_id"] == uid and p["status"] == "active" and p["start_date"] == START
    assert store.get_plan(uid, pid) == json.loads(json.dumps(plan))
    tasks = store.get_tasks(uid, pid)
    assert len(tasks) == sum(len(w["tasks"]) for w in plan["weekly"])
    assert {t["status"] for t in tasks} == {"not_started"}
    first = plan["weekly"][0]["tasks"][0]
    assert (tasks[0]["week"], tasks[0]["text"], tasks[0]["member"]) == (1, first["text"], first["member"])


def test_all_plan_sections_are_stored_for_restoring(users, plan_a, pid):
    conn = store.connect()
    row = conn.execute("SELECT * FROM project_plans WHERE project_id = ?", (pid,)).fetchone()
    plan = plan_a[1]
    assert row["architecture_md"] == plan["markdown"]["architecture"]
    assert json.loads(row["tech_stack_json"]) == plan["tech_stack"]
    assert json.loads(row["schema_json"]) == plan["schema"]
    assert json.loads(row["modules_json"]) == plan["modules"]
    assert json.loads(row["milestones_json"]) == plan["milestones"]
    assert len(json.loads(row["weekly_json"])) == 6
    assert "success" in json.loads(row["validation_json"])


def test_data_survives_restart_and_logout_login(db, users, plan_a, pid):
    store._ready.clear()  # simulates a new process
    again = auth.authenticate_user("priya@example.com", "password-one")  # "login" after logout
    assert again["id"] == users["a"]["id"]
    assert [p["id"] for p in store.list_projects(again["id"])] == [pid]
    assert store.get_plan(again["id"], pid)["title"] == "Orbit"


def test_multiple_projects_per_user_newest_first(users, plan_a):
    brief, plan = plan_a
    ids = [store.create_project(users["a"]["id"], {**brief, "title": f"P{i}"}, plan, start_date=START) for i in range(3)]
    listed = store.list_projects(users["a"]["id"])
    assert [p["id"] for p in listed] == ids[::-1]
    assert [p["title"] for p in listed] == ["P2", "P1", "P0"]
    assert all(p["total_tasks"] > 0 and p["pct"] == 0 and p["plans"] == 1 for p in listed)


def test_create_for_unknown_user_is_rejected(db, plan_a):
    with pytest.raises(store.NotFound):
        store.create_project(999, *plan_a, start_date=START)


def test_dev_demo_plan_without_weekly_tasks_still_saves(users):
    from nexora import data
    import copy
    plan = copy.deepcopy(data.ORBIT_PLAN)
    plan["source"] = "demo"
    pid = store.create_project(users["a"]["id"], {"title": "Demo"}, plan, start_date=START)
    assert len(store.get_tasks(users["a"]["id"], pid)) == sum(m["tasks"] for m in plan["modules"])


# ------------------------------------------------------------------ immutability
def test_original_plan_and_planned_task_fields_cannot_be_changed(users, pid):
    conn = store.connect()
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        conn.execute("UPDATE project_plans SET plan_json = '{}' WHERE project_id = ?", (pid,))
    for column in ("week", "text", "member"):
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute(f"UPDATE tasks SET {column} = 99 WHERE project_id = ?", (pid,))


def test_progress_updates_never_change_the_original_plan(users, plan_a, pid):
    uid = users["a"]["id"]
    tasks = store.get_tasks(uid, pid)
    store.set_task_statuses(uid, pid, {t["id"]: "completed" for t in tasks[:5]}, week=1)
    store.submit_weekly_update(uid, pid, 1, {tasks[6]["id"]: "delayed"}, "late", "n", "g", today=START)
    store.update_project(uid, pid, title="Renamed", start_date=date(2027, 1, 4))
    assert store.get_plan(uid, pid) == json.loads(json.dumps(plan_a[1]))
    assert [(t["week"], t["text"]) for t in store.get_tasks(uid, pid)] == [(t["week"], t["text"]) for t in tasks]


# ------------------------------------------------------------------ ownership / isolation
def test_other_user_sees_nothing(users, pid):
    b = users["b"]["id"]
    assert store.list_projects(b) == []
    for call in (lambda: store.get_project(b, pid), lambda: store.get_plan(b, pid),
                 lambda: store.get_tasks(b, pid), lambda: store.list_weekly_updates(b, pid),
                 lambda: store.get_weekly_update(b, pid, 1), lambda: store.list_report_revisions(b, pid, 1)):
        with pytest.raises(store.NotFound):
            call()


def test_other_user_cannot_modify_or_delete(users, pid):
    a, b = users["a"]["id"], users["b"]["id"]
    task = store.get_tasks(a, pid)[0]
    attempts = [
        lambda: store.update_project(b, pid, title="hacked"),
        lambda: store.delete_project(b, pid),
        lambda: store.set_task_statuses(b, pid, {task["id"]: "completed"}),
        lambda: store.submit_weekly_update(b, pid, 1, {}, "x", "y", "z", today=START),
    ]
    for attempt in attempts:
        with pytest.raises(store.NotFound):
            attempt()
    assert store.get_project(a, pid)["title"] == "Orbit"
    assert store.get_tasks(a, pid)[0]["status"] == "not_started"
    assert store.list_weekly_updates(a, pid) == []


def test_missing_project_looks_the_same_as_foreign_project(users, pid):
    with pytest.raises(store.NotFound) as foreign:
        store.get_project(users["b"]["id"], pid)
    with pytest.raises(store.NotFound) as missing:
        store.get_project(users["b"]["id"], 424242)
    assert str(foreign.value) == str(missing.value)


def test_each_user_keeps_their_own_projects(users, plan_a):
    brief, plan = plan_a
    pa = store.create_project(users["a"]["id"], {**brief, "title": "A-only"}, plan, start_date=START)
    pb = store.create_project(users["b"]["id"], {**brief, "title": "B-only"}, plan, start_date=START)
    assert [p["title"] for p in store.list_projects(users["a"]["id"])] == ["A-only"]
    assert [p["title"] for p in store.list_projects(users["b"]["id"])] == ["B-only"]
    store.delete_project(users["a"]["id"], pa)
    assert [p["id"] for p in store.list_projects(users["b"]["id"])] == [pb]


def test_task_ids_from_another_project_are_rejected_atomically(users, plan_a):
    brief, plan = plan_a
    a = users["a"]["id"]
    p1 = store.create_project(a, brief, plan, start_date=START)
    p2 = store.create_project(a, brief, plan, start_date=START)
    own, foreign = store.get_tasks(a, p1)[0], store.get_tasks(a, p2)[0]
    with pytest.raises(store.NotFound):
        store.set_task_statuses(a, p1, {own["id"]: "completed", foreign["id"]: "completed"}, week=1)
    assert store.get_tasks(a, p1)[0]["status"] == "not_started"  # nothing half-applied
    assert store.get_tasks(a, p2)[0]["status"] == "not_started"


def test_delete_removes_everything_of_the_project(users, pid):
    a = users["a"]["id"]
    store.submit_weekly_update(a, pid, 1, {}, "c", "n", "g", today=START)
    store.delete_project(a, pid)
    conn = store.connect()
    for table in ("projects", "project_plans", "tasks", "weekly_updates"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2  # accounts untouched


# ------------------------------------------------------------------ task statuses
def test_task_status_update_is_permanent_and_validated(users, pid):
    a = users["a"]["id"]
    t0, t1 = store.get_tasks(a, pid)[:2]
    assert store.set_task_statuses(a, pid, {t0["id"]: "completed", t1["id"]: "in_progress"}, week=2) == 2
    store._ready.clear()
    again = {t["id"]: t for t in store.get_tasks(a, pid)}
    assert again[t0["id"]]["status"] == "completed" and again[t0["id"]]["completed_week"] == 2
    assert again[t1["id"]]["status"] == "in_progress" and again[t1["id"]]["completed_week"] is None
    assert store.set_task_statuses(a, pid, {t0["id"]: "completed"}) == 0  # unchanged
    store.set_task_statuses(a, pid, {t0["id"]: "not_started"})
    assert store.get_tasks(a, pid)[0]["completed_week"] is None
    with pytest.raises(store.InvalidInput):
        store.set_task_statuses(a, pid, {t0["id"]: "finished"})


def test_project_completes_and_reopens_automatically(users, pid):
    a = users["a"]["id"]
    tasks = store.get_tasks(a, pid)
    store.set_task_statuses(a, pid, {t["id"]: "completed" for t in tasks}, week=6)
    assert store.get_project(a, pid)["status"] == "completed"
    assert store.list_projects(a)[0]["pct"] == 100
    store.set_task_statuses(a, pid, {tasks[0]["id"]: "in_progress"})
    assert store.get_project(a, pid)["status"] == "active"


# ------------------------------------------------------------------ weekly reports
def test_weekly_report_saved_with_snapshot_and_dates(users, pid):
    a = users["a"]["id"]
    tasks = store.get_tasks(a, pid)
    wk1 = [t for t in tasks if t["week"] == 1]
    r = store.submit_weekly_update(a, pid, 1, {wk1[0]["id"]: "completed", wk1[1]["id"]: "in_progress"},
                                   "API slow", "Good start", "Finish models", today=date(2026, 12, 20))
    assert r["week"] == 1 and r["revision"] == 1
    assert (r["period_start"], r["period_end"], r["submitted_at"]) == ("2026-12-14", "2026-12-20", "2026-12-20")
    assert r["completed"] == [wk1[0]["id"]] and r["in_progress"] == [wk1[1]["id"]]
    assert r["delayed"] == []  # nothing is overdue during week 1 itself
    assert len(r["completed"]) + len(r["in_progress"]) + len(r["not_started"]) + len(r["delayed"]) == len(tasks)
    assert (r["challenges"], r["notes"], r["next_goals"]) == ("API slow", "Good start", "Finish models")
    assert r["submitted_by"] == a and 0 < r["actual_pct"] < r["planned_pct"] <= 100
    # statuses were saved in the same step
    assert {t["id"]: t["status"] for t in store.get_tasks(a, pid)}[wk1[0]["id"]] == "completed"


def test_one_report_per_week_unless_revised(users, pid):
    a = users["a"]["id"]
    store.submit_weekly_update(a, pid, 2, {}, "first", "", "", today=START)
    with pytest.raises(store.Conflict):
        store.submit_weekly_update(a, pid, 2, {}, "dup", "", "", today=START)
    assert len(store.list_weekly_updates(a, pid)) == 1
    r = store.submit_weekly_update(a, pid, 2, {}, "second", "", "", today=START, revise=True)
    assert r["revision"] == 2 and r["challenges"] == "second"
    assert len(store.list_weekly_updates(a, pid)) == 1
    old = store.list_report_revisions(a, pid, 2)
    assert [(o["revision"], o["snapshot"]["challenges"]) for o in old] == [(1, "first")]
    with pytest.raises(store.InvalidInput):
        store.submit_weekly_update(a, pid, 3, {}, "", "", "", today=START, revise=True)


def test_history_is_kept_newest_first(users, pid):
    a = users["a"]["id"]
    for w in (1, 3, 2):
        store.submit_weekly_update(a, pid, w, {}, f"w{w}", "", "", today=START)
    assert [r["week"] for r in store.list_weekly_updates(a, pid)] == [3, 2, 1]


@pytest.mark.parametrize("week", [0, 7, -1, "2"])
def test_report_week_must_be_inside_the_project(users, pid, week):
    with pytest.raises(store.InvalidInput):
        store.submit_weekly_update(users["a"]["id"], pid, week, {}, "", "", "", today=START)


def test_invalid_report_changes_nothing(users, pid):
    a = users["a"]["id"]
    t = store.get_tasks(a, pid)[0]
    with pytest.raises(store.InvalidInput):
        store.submit_weekly_update(a, pid, 1, {t["id"]: "completed", store.get_tasks(a, pid)[1]["id"]: "bogus"},
                                   "", "", "", today=START)
    assert store.get_tasks(a, pid)[0]["status"] == "not_started"
    assert store.list_weekly_updates(a, pid) == []
    with pytest.raises(store.InvalidInput):
        store.submit_weekly_update(a, pid, 1, {}, "x" * 5001, "", "", today=START)


def test_rename_validation_and_start_date(users, pid):
    a = users["a"]["id"]
    store.update_project(a, pid, title="  New name ", description="d", start_date="2027-01-04")
    p = store.get_project(a, pid)
    assert (p["title"], p["description"], p["start_date"]) == ("New name", "d", date(2027, 1, 4))
    for bad in ({"title": " "}, {"start_date": "not-a-date"}):
        with pytest.raises(store.InvalidInput):
            store.update_project(a, pid, **bad)


def test_upgrading_a_copy_of_the_shipped_database_keeps_the_account(db, monkeypatch):
    """The real nexora/nexora_users.db (opened read-only here) migrates safely."""
    import shutil
    from pathlib import Path

    shipped = Path(auth.__file__).resolve().parent / "nexora_users.db"
    if not shipped.exists():
        pytest.skip("no shipped database in this checkout")
    copy = db / "shipped.db"
    shutil.copy(shipped, copy)
    monkeypatch.setattr(auth, "DB_PATH", copy)
    store._ready.clear()
    users_before = sqlite3.connect(copy).execute("SELECT * FROM users ORDER BY id").fetchall()
    store.migrate()
    assert sqlite3.connect(copy).execute("SELECT * FROM users ORDER BY id").fetchall() == users_before
    assert len(list((db / "backups").glob("shipped.db.*.bak"))) == 0
    assert store.migrate() == []
