"""Executes the Streamlit views against a stub ``streamlit`` module and a temp database.

Proves: generation saves a project for the logged-in user, the dashboard / projects /
plan / timeline / weekly pages show that user's data only (never demo data), and the
weekly form really stores reports. Visual layout still needs a look in a real browser.
"""

import importlib
import os
import re
import sys
from pathlib import Path

import pytest

from tests import stub_streamlit
from tests.helpers import make_plan
from tests.samples import ARCH_NESTED

BRIEF = {"title": "Orbit — <b>Hub</b>", "description": "Build a searchable knowledge hub for teams.",
         "project_type": "Web application", "team_size": 4, "duration_weeks": 6, "skill_level": "Beginner"}


def _app_modules():
    return {n: m for n, m in sys.modules.items() if n == "nexora" or n.startswith("nexora.")}


def _purge():
    for name in _app_modules():
        sys.modules.pop(name, None)


@pytest.fixture
def ui(monkeypatch, fake_llm, db, users):
    st = stub_streamlit.build()
    monkeypatch.setitem(sys.modules, "streamlit", st)
    original = _app_modules()   # other test modules hold references to these - put them back afterwards
    _purge()
    fake_llm.architecture = ARCH_NESTED
    # the views must see the temp database
    nauth = importlib.import_module("nexora.auth")
    monkeypatch.setattr(nauth, "DB_PATH", Path(os.environ["NEXORA_DB_PATH"]))
    st.auth, st.users = nauth, users
    st.store = importlib.import_module("nexora.store")
    st.store._ready.clear()
    st.session = importlib.import_module("nexora.session")
    st.components = importlib.import_module("nexora.components")
    st.views = {n: importlib.import_module(f"nexora.views.{n}")
                for n in ("workspace", "plan", "timeline", "create", "dashboard", "projects", "weekly")}
    login(st, "a")
    yield st
    _purge()
    sys.modules.update(original)


def login(st, who):
    st.session.clear_user_state()
    st.session_state.update(user=dict(st.users[who]), page="dashboard")
    st.captured.clear(); st.messages.clear(); st.buttons.clear()


def text(st):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", "\n".join(st.captured)))


def stats(st):
    """{label: value} of the dashboard stat cards."""
    return dict(re.findall(r'class="l">([^<]+)</div><div class="v">([^<]+)</div>', "\n".join(st.captured)))


def generate(st, brief=BRIEF):
    st.session_state["pending_run"] = brief
    st.views["workspace"].render()


# ------------------------------------------------------------------ generation saves
def test_generation_saves_project_for_the_logged_in_user(ui):
    generate(ui)
    uid = ui.users["a"]["id"]
    projects = ui.store.list_projects(uid)
    assert len(projects) == 1 and projects[0]["owner_id"] == uid
    assert projects[0]["title"] == BRIEF["title"] and projects[0]["total_tasks"] > 0
    assert ui.session_state["current_project_id"] == projects[0]["id"]
    assert ui.store.list_projects(ui.users["b"]["id"]) == []
    html = "\n".join(ui.captured)
    assert "PLAN COMPLETE" in html and "View project plan" in ui.buttons
    assert not [m for m in ui.messages if m[0] == "error"]


def test_failed_generation_saves_nothing(ui, fake_llm):
    fake_llm.pm_down = True
    generate(ui)
    assert ui.store.list_projects(ui.users["a"]["id"]) == []
    assert any(k == "error" and "Project Manager failed" in t for k, t in ui.messages)
    assert "Back to project brief" in ui.buttons


def test_workspace_without_a_run_shows_empty_state_not_demo(ui):
    ui.views["workspace"].render()
    t = text(ui)
    assert "No generation in progress" in t and "Orbit" not in t and "PLAN COMPLETE" not in t


def test_unsaveable_plan_is_reported_with_download(ui, monkeypatch):
    def boom(*a, **k):
        raise ui.store.StoreError("disk full")
    monkeypatch.setattr(ui.store, "create_project", boom)
    generate(ui)
    assert any(k == "error" and "could NOT be saved" in t for k, t in ui.messages)
    assert "Download the generated blueprint (.md)" in ui.buttons


def test_create_form_has_no_sample_prefill(ui):
    ui.views["create"].render()
    assert ui.session_state["f_title"] == "" and ui.session_state["f_desc"] == ""
    assert "Orbit" not in text(ui)


# ------------------------------------------------------------------ dashboard
def test_new_user_sees_greeting_and_empty_state_without_demo_numbers(ui):
    ui.views["dashboard"].render()
    t = text(ui)
    assert "Good" in t and "Priya" in t and "Alex" not in t
    assert "No projects yet" in t and "Create your first project" in " ".join(ui.buttons)
    assert stats(ui) == {"Total projects": "0", "Active projects": "0", "Completed": "0",
                         "Plans generated": "0", "Overall progress": "0%"}
    for fake in ("Orbit", "Pulse", "Finch", "NOV 29", "Milestone 02", "In 4 days"):
        assert fake not in t, fake
    assert "UP NEXT" not in t


def test_dashboard_shows_saved_projects_and_real_stats(ui, fake_llm):
    generate(ui)
    brief, plan = make_plan(fake_llm, title="Second")
    uid = ui.users["a"]["id"]
    pid2 = ui.store.create_project(uid, brief, plan)
    tasks = ui.store.get_tasks(uid, pid2)
    ui.store.set_task_statuses(uid, pid2, {t["id"]: "completed" for t in tasks}, week=6)
    ui.captured.clear()
    ui.views["dashboard"].render()
    t = text(ui)
    st_ = stats(ui)
    assert (st_["Total projects"], st_["Active projects"], st_["Completed"], st_["Plans generated"]) == ("2", "1", "1", "2")
    assert st_["Overall progress"] not in ("0%", "100%")  # one finished project + one untouched
    assert "Second" in t and "Completed" in t and "Plan ready" in t
    assert "UP NEXT" in t and "<b>Hub" not in "\n".join(ui.captured)


def test_dashboard_is_isolated_between_users(ui, fake_llm):
    generate(ui)  # user A creates "Orbit - <b>Hub</b>"
    login(ui, "b")
    ui.views["dashboard"].render()
    t = text(ui)
    assert "Omar" in t and "Priya" not in t and "Hub" not in t and "No projects yet" in t
    ui.views["projects"].render()
    assert "You have no projects yet" in text(ui)
    login(ui, "a")
    ui.views["dashboard"].render()
    assert "Hub" in text(ui) and "Priya" in text(ui)


def test_logout_login_restores_projects_and_clears_session_state(ui):
    generate(ui)
    ui.session.clear_user_state()  # what logout does
    assert "current_project_id" not in ui.session_state and "workspace" not in ui.session_state
    login(ui, "a")
    ui.views["projects"].render()
    assert "Hub" in text(ui)


def test_user_b_cannot_see_a_via_a_stale_session_project_id(ui):
    generate(ui)
    pid = ui.session_state["current_project_id"]
    ui.session_state.update(user=dict(ui.users["b"]))  # switched account, stale id left behind
    ui.session_state["current_project_id"] = pid
    ui.captured.clear()
    ui.views["plan"].render()
    t = text(ui)
    assert "No project selected" in t and "Hub" not in t
    assert "current_project_id" not in ui.session_state


# ------------------------------------------------------------------ chrome
def test_topbar_has_only_the_breadcrumb(ui):
    ui.components.topbar("dashboard")
    html = "\n".join(ui.captured)
    assert "Workspace" in html and "Dashboard" in html
    for gone in ("Search projects", "nx-search", "<circle", "PRIYA", "DEMO", "nx-top-right"):
        assert gone not in html, gone


def test_sidebar_shows_real_progress_and_the_account_block(ui):
    ui.components.sidebar("dashboard", "Priya's workspace", "0 project(s)", None)
    t = text(ui)
    assert "No projects yet" in t and "Demo workspace" not in t and "University" not in t and "Pro plan" not in t
    assert "Priya Shah" in t and ui.users["a"]["email"] in t
    assert {"Weekly progress", "My projects", "Timeline", "Profile", "Settings",
            "Help & documentation", "Log out"} <= set(ui.buttons)
    assert "Help &amp; documentation" not in "\n".join(ui.captured)  # no longer static text


def test_demo_badge_only_in_explicit_demo_mode(ui, monkeypatch):
    backend = importlib.import_module("nexora.backend")
    monkeypatch.setattr(backend, "MODE", "demo")
    ui.components.topbar("dashboard")
    assert "DEMO MODE" in text(ui)


# ------------------------------------------------------------------ project pages
def test_plan_and_timeline_load_the_saved_project(ui):
    generate(ui)
    ui.captured.clear()
    ui.views["plan"].render()
    t = text(ui)
    assert "Original AI-generated plan" in t and "Task allocation by member" in t
    assert "<b>Hub</b>" not in "\n".join(ui.captured)
    ui.captured.clear()
    ui.views["timeline"].render()
    t = text(ui)
    for word in ("Planned vs actual", "Weekly progress history", "Foundation ready", "Overall progress (actual)",
                 "No weekly reports have been submitted yet", "Light bar = planned"):
        assert word in t, word


def test_pages_without_projects_show_empty_state(ui):
    for page in ("plan", "timeline", "weekly"):
        ui.captured.clear(); ui.buttons.clear()
        ui.views[page].render()
        assert "No project selected" in text(ui) and "Create a project" in ui.buttons


def test_projects_page_lists_and_manages(ui):
    generate(ui)
    ui.captured.clear()
    ui.views["projects"].render()
    t = text(ui)
    assert "Hub" in t and "tasks" in t and "Planned" not in t
    assert {"Project plan", "Timeline", "Weekly progress"} <= set(ui.buttons)


def test_weekly_page_renders_and_submit_stores_report(ui):
    generate(ui)
    ui.captured.clear()
    ui.views["weekly"].render()
    t = text(ui)
    assert "Actual progress" in t and "Planned progress" in t and "Reports submitted" in t
    uid, pid = ui.users["a"]["id"], ui.session_state["current_project_id"]
    assert ui.store.list_weekly_updates(uid, pid) == []
    ui.submit_flag = True
    ui.text_values.update({"Challenges and blockers": "Blocked on API", "Notes from the team lead": "ok",
                           "Goals for next week": "finish db"})
    ui.views["weekly"].render()
    reports = ui.store.list_weekly_updates(uid, pid)
    assert len(reports) == 1 and reports[0]["challenges"] == "Blocked on API"
    assert ui.session_state["progress_flash"].startswith("Week")
    # a second submit for the same week is a revision, never a duplicate
    ui.views["weekly"].render()
    reports = ui.store.list_weekly_updates(uid, pid)
    assert len(reports) == 1 and reports[0]["revision"] == 2
    ui.submit_flag = False
    ui.captured.clear()
    ui.views["weekly"].render()
    assert any(l.startswith("[expander] Week") and "planned" in l for l in ui.captured)  # history entry
    assert ("text", "Blocked on API") in ui.messages
    assert any("Reports submitted" in c and 'class="v">1<' in c for c in ui.captured)
