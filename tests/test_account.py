"""Login look, profile, settings, central logout and help (item list of the final UI-fix request)."""

import importlib
import re
import sys

import pytest

from tests.helpers import make_plan
from tests.test_views import BRIEF, generate, login, text, ui  # noqa: F401  (ui is a fixture)


def view(name):
    return importlib.import_module(f"nexora.views.{name}")


def submit(st, label, **fields):
    st.submit_flag, st.submit_label, st.text_values = True, label, fields


def row(auth, email):
    import sqlite3
    con = sqlite3.connect(auth.DB_PATH)
    try:
        return con.execute("SELECT id, name, email, salt, password_hash FROM users WHERE email=?", (email,)).fetchone()
    finally:
        con.close()


# ================================================================ auth functions
def test_get_user_never_returns_password_data(ui):
    rec = ui.auth.get_user(ui.users["a"]["id"])
    assert rec == {"id": ui.users["a"]["id"], "name": "Priya Shah", "email": "priya@example.com"}
    assert ui.auth.get_user(99999) is None


def test_update_profile_saves_trimmed_name_and_lowercase_email_only_for_that_user(ui):
    a, b = ui.users["a"], ui.users["b"]
    before_hash, before_b = row(ui.auth, "priya@example.com")[3:], row(ui.auth, "omar@example.com")
    assert ui.auth.update_profile(a["id"], "  Priya S.  ", " Priya.New@Example.COM ") == (True, "Profile updated successfully!")
    assert ui.auth.get_user(a["id"]) == {"id": a["id"], "name": "Priya S.", "email": "priya.new@example.com"}
    assert row(ui.auth, "priya.new@example.com")[3:] == before_hash      # password untouched
    assert row(ui.auth, "omar@example.com") == before_b                    # other account untouched
    assert ui.auth.authenticate_user("priya.new@example.com", "password-one")["id"] == a["id"]
    assert ui.auth.authenticate_user("priya@example.com", "password-one") is None


@pytest.mark.parametrize("name,email", [("", "x@y.zz"), ("X", ""), ("X", "plain"), ("X", "a@b"), ("X", "a b@c.de"), ("X", "@c.de")])
def test_update_profile_rejects_bad_input(ui, name, email):
    ok, msg = ui.auth.update_profile(ui.users["a"]["id"], name, email)
    assert not ok and msg
    assert ui.auth.get_user(ui.users["a"]["id"])["email"] == "priya@example.com"


def test_update_profile_rejects_a_duplicate_email_in_any_case(ui):
    ok, msg = ui.auth.update_profile(ui.users["a"]["id"], "Priya", "OMAR@example.com")
    assert not ok and "already used" in msg
    assert ui.auth.get_user(ui.users["a"]["id"]) == {**ui.users["a"], "name": "Priya Shah"}
    assert ui.auth.get_user(ui.users["b"]["id"])["email"] == "omar@example.com"


def test_update_profile_may_keep_own_email_and_unknown_id_creates_nothing(ui):
    assert ui.auth.update_profile(ui.users["a"]["id"], "Priya Renamed", "priya@example.com")[0]
    assert ui.auth.update_profile(424242, "Ghost", "ghost@example.com") == (False, "Account not found.")
    assert row(ui.auth, "ghost@example.com") is None


def test_change_password_roundtrip(ui):
    uid = ui.users["a"]["id"]
    assert not ui.auth.change_password(uid, "wrong", "new-password-1")[0]
    assert not ui.auth.change_password(uid, "password-one", "short")[0]
    assert ui.auth.change_password(uid, "password-one", "new-password-1")[0]
    assert ui.auth.authenticate_user("priya@example.com", "password-one") is None
    assert ui.auth.authenticate_user("priya@example.com", "new-password-1")["id"] == uid
    assert ui.auth.authenticate_user("omar@example.com", "password-two")  # other user unaffected


# ================================================================ central logout
def test_logout_clears_user_and_per_user_state_but_keeps_saved_projects(ui):
    generate(ui)
    ui.session_state.update(login_email="x", login_password="y", remember_me=True, tsk1_1="done", after_login="plan")
    uid = ui.users["a"]["id"]
    assert len(ui.store.list_projects(uid)) == 1

    ui.session.logout()

    ss = ui.session_state
    assert ss["user"] is None and ss["page"] == "login" and ss["login_mode"] == "login"
    for gone in ("current_project_id", "workspace", "login_email", "login_password", "remember_me", "tsk1_1", "user_email"):
        assert gone not in ss or not ss[gone], gone
    assert ss["after_login"] == "dashboard"
    assert len(ui.store.list_projects(uid)) == 1                      # data intact
    assert ui.auth.authenticate_user("priya@example.com", "password-one")  # account intact


def test_sidebar_and_settings_logout_buttons_use_the_same_function(ui):
    ui.components.sidebar("dashboard", "w", "s", None)
    sidebar_cb = [k for lab, k in ui.button_calls if lab == "Log out"][-1]["on_click"]
    assert sidebar_cb is ui.session.logout
    ui.captured.clear(); ui.button_calls.clear()
    view("settings").render()
    assert [k for lab, k in ui.button_calls if lab == "Log out"][-1]["on_click"] is ui.session.logout


def test_logout_then_fresh_login_as_another_user_shows_only_their_data(ui):
    generate(ui)
    ui.session.logout()
    login(ui, "b")
    ui.views["projects"].render()
    assert "Hub" not in text(ui)
    login(ui, "a")
    ui.captured.clear()
    ui.views["projects"].render()
    assert "Hub" in text(ui)


# ================================================================ profile page
def test_profile_shows_stored_name_and_email_and_updates_them(ui):
    profile = view("profile")
    profile.render()
    t = text(ui)
    assert "Profile" in t
    assert {"Full name", "Email address"} <= {lab for lab, _ in ui.input_calls}
    shown = {lab: k["value"] for lab, k in ui.input_calls}
    assert shown == {"Full name": "Priya Shah", "Email address": "priya@example.com"}
    submit(ui, "save changes", **{"Full name": "Priya Patel", "Email address": "Priya.Patel@Example.com"})
    ui.messages.clear()
    profile.render()
    user = ui.session_state["user"]
    assert user["name"] == "Priya Patel" and user["email"] == "priya.patel@example.com"
    assert ui.session_state["user_email"] == "priya.patel@example.com"
    assert ui.auth.get_user(ui.users["a"]["id"])["email"] == "priya.patel@example.com"
    # the message survives the rerun and is shown once
    ui.submit_flag = False
    ui.messages.clear()
    profile.render()
    assert ("success", "Profile updated successfully!") in ui.messages
    ui.messages.clear()
    profile.render()
    assert not [m for m in ui.messages if m[0] == "success"]


def test_profile_duplicate_and_invalid_emails_show_errors_and_change_nothing(ui):
    profile = view("profile")
    submit(ui, "save changes", **{"Full name": "Priya", "Email address": "omar@example.com"})
    profile.render()
    assert any("already used" in m for k, m in ui.messages if k == "error")
    ui.messages.clear()
    submit(ui, "save changes", **{"Full name": "Priya", "Email address": "nonsense"})
    profile.render()
    assert any("valid email" in m for k, m in ui.messages if k == "error")
    assert ui.auth.get_user(ui.users["a"]["id"])["email"] == "priya@example.com"
    assert ui.session_state["user"]["email"] == "priya@example.com"


def test_profile_without_changes_says_so(ui):
    submit(ui, "save changes", **{"Full name": "Priya Shah", "Email address": "priya@example.com"})
    view("profile").render()
    assert ("info", "No changes to save.") in ui.messages


def test_profile_only_edits_the_logged_in_account(ui):
    submit(ui, "save changes", **{"Full name": "Hijack", "Email address": "hijack@example.com"})
    view("profile").render()
    assert ui.auth.get_user(ui.users["b"]["id"])["name"] == "Omar Khan"


# ================================================================ settings page
def test_settings_has_separate_account_password_and_session_sections(ui):
    view("settings").render()
    t = text(ui)
    assert "Account information" in t and "Change password" in t and "Session" in t
    assert "Priya Shah" in t and "priya@example.com" in t
    assert "Edit profile" in ui.buttons and "Log out" in ui.buttons
    ui.click("Edit profile")
    assert ui.session_state["page"] == "profile"


def test_settings_password_change_messages(ui):
    settings = view("settings")
    for fields, expected in [
        ({}, "fill in all"),
        ({"Current password": "password-one", "New password": "abcdefgh1", "Confirm new password": "different1"}, "do not match"),
        ({"Current password": "password-one", "New password": "password-one", "Confirm new password": "password-one"}, "different"),
        ({"Current password": "bad-guess", "New password": "abcdefgh1", "Confirm new password": "abcdefgh1"}, "incorrect"),
        ({"Current password": "password-one", "New password": "short", "Confirm new password": "short"}, "8 characters"),
    ]:
        ui.messages.clear()
        submit(ui, "update password", **fields)
        settings.render()
        assert any(expected in m for k, m in ui.messages if k == "error"), (fields, ui.messages)
    assert ui.auth.authenticate_user("priya@example.com", "password-one")      # still the old password

    ui.messages.clear()
    submit(ui, "update password", **{"Current password": "password-one", "New password": "brand-new-pw1",
                                     "Confirm new password": "brand-new-pw1"})
    settings.render()
    assert ("success", "Password changed successfully!") in ui.messages
    assert ui.auth.authenticate_user("priya@example.com", "brand-new-pw1")
    assert ui.auth.authenticate_user("omar@example.com", "password-two")


def test_password_fields_are_masked(ui):
    view("settings").render()
    pw = [k for lab, k in ui.input_calls if "password" in lab.lower()]
    assert len(pw) == 3 and all(k.get("type") == "password" for k in pw)


# ================================================================ help page + sidebar navigation
def test_help_page_covers_every_required_topic_and_nothing_invented(ui):
    view("help").render()
    t = text(ui) + " ".join(l for l in ui.captured)
    for topic in ("What NEXORA AI does", "How to create a project", "Software Architect", "Project Manager",
                  "How to read the generated project plan", "How to use the timeline",
                  "How to submit weekly progress", "How to manage saved projects", "Known limitations",
                  "Ollama", "Planned vs actual"):
        assert topic in t, topic
    for invented in ("export to pdf", "team chat", "notifications", "search projects"):
        assert invented not in t.lower()
    assert "Create a project" in ui.buttons


def test_help_names_buttons_that_really_exist(ui):
    """Button / page names quoted in the help text must exist in the app."""
    help_text = "\n".join(body for _, body in view("help").SECTIONS)
    src = "\n".join(
    open(f"nexora/views/{n}.py", encoding="utf-8").read()
    for n in ("create", "weekly", "plan", "projects", "workspace")
    )
    for label in ("Generate Project Plan", "Submit weekly report", "Task board", "Report history", "Manage"):
        assert label in help_text and label in src, label


@pytest.mark.parametrize("label,page", [("Profile", "profile"), ("Settings", "settings"),
                                        ("Help & documentation", "help"), ("Dashboard", "dashboard")])
def test_sidebar_navigation_targets(ui, label, page):
    ui.components.sidebar("dashboard", "w", "s", None)
    ui.click(label)
    assert ui.session_state["page"] == page


def test_every_routed_page_has_a_breadcrumb(ui):
    for key in ("profile", "settings", "help"):
        ui.captured.clear()
        ui.components.topbar(key)
        assert ui.components.CRUMBS[key] in text(ui)


# ================================================================ login view
def test_login_css_handles_autofill_placeholders_focus_and_native_password_toggle(ui):
    login_view = view("login")
    login_view.render()
    css = "\n".join(ui.captured)
    for needle in (":-webkit-autofill", ":autofill", "::placeholder", ":focus-within", "-webkit-text-fill-color",
                   "#b45cff", "[data-baseweb=\"input\"]", "stTextInput"):
        assert needle in css, needle
    assert "show_login_password" not in ui.session_state
    pw = [k for lab, k in ui.input_calls if lab == "Password"]
    assert pw and all(k["type"] == "password" for k in pw)     # Streamlit's built-in eye button does the toggling


def test_login_invalid_credentials_and_success(ui):
    ui.session.logout()
    login_view = view("login")
    submit(ui, "login", **{"Email address": "priya@example.com", "Password": "wrong-password"})
    login_view.render()
    assert any("Incorrect email or password" in m for k, m in ui.messages if k == "error")
    assert ui.session_state["user"] is None
    ui.messages.clear()
    submit(ui, "login", **{"Email address": "not-an-email", "Password": "x"})
    login_view.render()
    assert any("valid email" in m for k, m in ui.messages if k == "error")
    submit(ui, "login", **{"Email address": "", "Password": ""})
    login_view.render()
    submit(ui, "login", **{"Email address": " Priya@Example.com ", "Password": "password-one"})
    login_view.render()
    assert ui.session_state["user"]["email"] == "priya@example.com" and ui.session_state["page"] == "dashboard"


def test_signup_validates_then_creates_account_and_tells_the_user(ui):
    ui.session.logout()
    ui.session_state["login_mode"] = "signup"
    login_view = view("login")
    f = {"Full name": "New Person", "Email address": "new@example.com", "Password": "longenough1", "Confirm password": "longenough1"}
    for bad, expected in [({"Confirm password": "other"}, "do not match"), ({"Email address": "nope"}, "valid email"),
                          ({"Full name": ""}, "fill in all")]:
        ui.messages.clear()
        submit(ui, "create account", **{**f, **bad})
        login_view.render()
        assert any(expected in m for k, m in ui.messages if k == "error"), expected
    assert row(ui.auth, "new@example.com") is None
    submit(ui, "create account", **f)
    login_view.render()
    assert row(ui.auth, "new@example.com") is not None
    assert ui.session_state["login_mode"] == "login" and "login_notice" in ui.session_state
    ui.submit_flag = False
    ui.messages.clear()
    login_view.render()
    assert any("Account created" in m for k, m in ui.messages if k == "success")


def test_forgot_password_screen_renders_in_the_same_card(ui):
    ui.session.logout()
    ui.session_state["login_mode"] = "forgot"
    view("login").render()
    assert "Forgot Password?" in "\n".join(ui.captured) and "nexora_login_card" in "\n".join(ui.captured)
