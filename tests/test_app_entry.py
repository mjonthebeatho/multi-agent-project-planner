"""Runs app.py itself (routing, login guard, sidebar) against the stub streamlit."""

import importlib
import os
import runpy
import sys
from pathlib import Path

import pytest

from tests import stub_streamlit
from tests.helpers import make_plan

APP = Path(__file__).resolve().parent.parent / "app.py"


@pytest.fixture
def run_app(monkeypatch, db, users):
    originals = {}

    def run(page, user=None, **state):
        st = stub_streamlit.build()
        monkeypatch.setitem(sys.modules, "streamlit", st)
        if not originals:   # first run: sys.modules still holds only what the test modules imported
            originals.update({n: m for n, m in sys.modules.items() if n == "nexora" or n.startswith("nexora.")})
        for name in [n for n in sys.modules if n == "nexora" or n.startswith("nexora.")]:
            monkeypatch.delitem(sys.modules, name, raising=False)
        st.session_state.update(page=page, **state)
        if user:
            st.session_state["user"] = dict(users[user])
        runpy.run_path(str(APP))
        return st
    yield run
    for name in [n for n in sys.modules if n == "nexora" or n.startswith("nexora.")]:
        sys.modules.pop(name, None)
    sys.modules.update(originals)


def test_logged_out_user_is_sent_to_login(run_app):
    st = run_app("projects")
    assert st.session_state["page"] == "login"


@pytest.mark.parametrize("page", ["dashboard", "create", "ai", "projects", "plan", "timeline", "progress"])
def test_every_page_renders_for_a_new_user_without_demo_content(run_app, page):
    st = run_app(page, "a")
    html = "\n".join(st.captured)
    assert not [m for m in st.messages if m[0] == "error"]
    for demo in ("Alex", "Demo workspace", "University presentation", "Pro plan", "Orbit"):
        assert demo not in html, demo
    assert "Priya" in html


def test_dashboard_through_app_counts_only_own_projects(run_app, users, fake_llm):
    from tests.helpers import make_plan
    run_app("dashboard", "a")  # makes sure modules are loaded once
    store = sys.modules["nexora.store"]
    brief, plan = make_plan(fake_llm)
    store.create_project(users["a"]["id"], brief, plan)
    st_a = run_app("dashboard", "a")
    st_b = run_app("dashboard", "b")
    assert "1 project(s)" in "\n".join(st_a.captured) and "0 project(s)" in "\n".join(st_b.captured)
    assert "Orbit" in "\n".join(st_a.captured) and "Orbit" not in "\n".join(st_b.captured)


def test_logout_clears_project_state(run_app):
    st = run_app("dashboard", "a", current_project_id=5, workspace={"x": 1})
    session = sys.modules["nexora.session"]
    session.clear_user_state()
    assert "current_project_id" not in st.session_state and "workspace" not in st.session_state


# ---------------------------------------------------------------- account pages through app.py
@pytest.mark.parametrize("page", ["profile", "settings", "help"])
def test_account_pages_are_protected_when_logged_out(run_app, page):
    st = run_app(page)
    assert st.session_state["page"] == "login"
    assert st.session_state["after_login"] == page
    assert not st.session_state["user"]


@pytest.mark.parametrize("page", ["profile", "settings", "help"])
def test_account_pages_render_for_a_logged_in_user(run_app, page):
    st = run_app(page, "a")
    html = "\n".join(st.captured) + " ".join(m[1] for m in st.messages)
    assert st.session_state["page"] == page
    assert not [m for m in st.messages if m[0] == "error"]
    assert "Priya Shah" in html and "priya@example.com" in html       # sidebar account block
    assert "Search projects" not in html and "nx-search" not in html  # removed top bar items
    assert {"Profile", "Settings", "Help & documentation", "Log out"} <= set(st.buttons)


def test_logout_blocks_protected_pages_keeps_data_and_a_new_login_works(run_app, users, fake_llm):
    st = run_app("dashboard", "a")
    store = sys.modules["nexora.store"]
    brief, plan = make_plan(fake_llm)
    store.create_project(users["a"]["id"], brief, plan)
    st = run_app("settings", "a", current_project_id=1)
    st.click("Log out")                                   # the sidebar / settings button callback
    assert st.session_state["user"] is None and st.session_state["page"] == "login"
    assert "current_project_id" not in st.session_state
    for page in ("dashboard", "projects", "settings", "profile", "help", "plan"):
        again = run_app(page)                             # nobody logged in any more
        assert again.session_state["page"] == "login", page
    fresh = run_app("dashboard", "a")                     # log in again
    html = "\n".join(fresh.captured)
    assert "Orbit" in html and "1 project(s)" in html
