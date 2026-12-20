"""Smoke test with the REAL Streamlit (skipped when Streamlit is not installed)."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_landing_page_renders_without_exception():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception


def test_protected_page_redirects_to_login_when_logged_out():
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["page"] = "plan"
    at.run()
    assert not at.exception
    assert at.session_state["page"] == "login"


def test_plan_page_renders_when_logged_in():
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["page"] = "plan"
    at.session_state["user"] = {"id": 999999, "name": "Test", "email": "t@example.com"}
    at.run()
    assert not at.exception


@pytest.mark.parametrize("page", ["projects", "progress", "timeline", "profile", "settings", "help"])
def test_new_pages_redirect_to_login_when_logged_out(page):
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["page"] = page
    at.run()
    assert not at.exception
    assert at.session_state["page"] == "login"
