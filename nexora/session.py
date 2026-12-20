"""Who is logged in and which project is open (Streamlit session helpers)."""
from __future__ import annotations

import streamlit as st

from . import auth, store

# Everything below is per-user state and is wiped on login / logout so that one
# account can never see another account's leftovers. (The database queries are
# ownership-checked anyway; this keeps the UI clean too.)
_USER_KEYS = ("current_project_id", "plan", "workspace", "pending_run", "form_error",
              "f_title", "f_desc", "f_type", "f_team", "f_weeks", "f_skill", "unsaved_markdown",
              "projects_flash", "progress_flash", "progress_rev")


def user_id() -> int | None:
    user = st.session_state.get("user")
    if isinstance(user, dict):
        return user.get("id")
    return None


def user_name() -> str:
    user = st.session_state.get("user")
    if isinstance(user, dict):
        return (user.get("name") or "").strip()
    return str(user or "").strip()


def first_name() -> str:
    name = user_name()
    return name.split()[0] if name else ""


def clear_user_state() -> None:
    ss = st.session_state
    for key in _USER_KEYS:
        ss.pop(key, None)
    for key in [k for k in ss.keys() if str(k).startswith(("tsk", "proj_switch_", "wk_", "later_", "board_", "pj_"))]:
        ss.pop(key, None)


def user_email() -> str:
    user = st.session_state.get("user")
    return (user.get("email") or "").strip() if isinstance(user, dict) else ""


def refresh_user() -> dict | None:
    """Reload name / email of the logged-in user from the database into the session."""
    uid = user_id()
    record = auth.get_user(uid) if uid is not None else None
    if record is None:
        return None
    st.session_state.user = record
    st.session_state.user_email = record["email"]
    return record


# Login-form widgets and flags that must not survive a logout.
_LOGIN_KEYS = ("login_email", "login_password", "show_login_password", "remember_me",
               "authenticated", "user_email", "login_notice", "flash")


def logout() -> None:
    """The one logout: forget the user and every piece of per-user UI state, show the login page.

    Only session state is touched - saved projects and accounts stay in the database.
    Safe to use as a button ``on_click`` callback (no ``st.rerun`` needed).
    """
    ss = st.session_state
    clear_user_state()
    for key in _LOGIN_KEYS:
        ss.pop(key, None)
    for key in [k for k in ss.keys() if str(k).startswith(("acct_", "pw_", "prof_"))]:
        ss.pop(key, None)
    ss.user = None
    ss.user_email = ""
    ss.login_mode = "login"
    ss.after_login = "dashboard"
    ss.page = "login"


def set_flash(kind: str, message: str) -> None:
    """Remember one message for the next run (shown after a rerun that would otherwise erase it)."""
    st.session_state["flash"] = (kind, message)


def show_flash() -> None:
    kind, message = st.session_state.pop("flash", (None, None))
    if message:
        getattr(st, kind if kind in ("success", "error", "info", "warning") else "info")(message)


def select_project(project_id: int | None) -> None:
    if project_id is None:
        st.session_state.pop("current_project_id", None)
    else:
        st.session_state.current_project_id = project_id


def current_project() -> dict | None:
    """The open project of the logged-in user: the selected one, else the newest."""
    uid = user_id()
    if uid is None:
        return None
    pid = st.session_state.get("current_project_id")
    if pid is not None:
        try:
            return store.get_project(uid, pid)
        except store.NotFound:
            select_project(None)
    projects = store.list_projects(uid)
    if projects:
        select_project(projects[0]["id"])
        return projects[0]
    return None


def project_switcher(page: str) -> dict | None:
    """Small 'Project: [...]' selector shown on plan / timeline / progress pages."""
    uid = user_id()
    project = current_project()
    if uid is None or project is None:
        return project
    projects = store.list_projects(uid)
    if len(projects) > 1:
        ids = [p["id"] for p in projects]
        titles = {p["id"]: p["title"] for p in projects}
        picked = st.selectbox("Project", ids, index=ids.index(project["id"]),
                              format_func=lambda i: titles[i],
                              key=f"proj_switch_{page}_{project['id']}")
        if picked != project["id"]:
            select_project(picked)
            st.rerun()
    return project
