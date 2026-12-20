
"""NEXORA AI — Main Streamlit Application"""

import sys
from pathlib import Path

import streamlit as st


# ==================================================
# 1. PROJECT PATH
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ==================================================
# 2. STREAMLIT CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="NEXORA AI",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ==================================================
# 3. PROJECT IMPORTS
# ==================================================

from nexora import data, portfolio, session, store, theme
from nexora.components import sidebar

from nexora.views import (
    create,
    dashboard,
    landing,
    login,
    plan,
    timeline,
    workspace,
    settings,
    profile,
    help as help_page,
    projects,
    weekly,
)


# ==================================================
# 4. PAGE ROUTING
# ==================================================

VIEWS = {
    "landing": landing.render,
    "dashboard": dashboard.render,
    "create": create.render,
    "ai": workspace.render,
    "plan": plan.render,
    "timeline": timeline.render,
    "projects": projects.render,
    "progress": weekly.render,
    "login": login.render,
    "settings": settings.render,
    "profile": profile.render,
    "help": help_page.render,
}

PUBLIC = {"landing", "login"}


# ==================================================
# 5. SESSION INITIALIZATION
# ==================================================

def init_state():

    ss = st.session_state

    if "page" not in ss:
        requested = st.query_params.get("page", "landing")

        ss.page = (
            requested if requested in VIEWS
            else "landing"
        )

    ss.setdefault("user", None)
    ss.setdefault("user_email", "")
    ss.setdefault("login_mode", "login")
    ss.setdefault("after_login", "dashboard")


# ==================================================
# 6. INITIALIZE APPLICATION
# ==================================================

init_state()

ss = st.session_state


# ==================================================
# 7. LOGIN PROTECTION
# ==================================================

# Prevent unauthorized access to protected pages

if ss.page not in PUBLIC and not ss.user:

    ss.after_login = ss.page
    ss.page = "login"


# Redirect logged-in users away from login page

elif ss.page == "login" and ss.user:

    destination = ss.get("after_login", "dashboard")

    ss.page = (
        destination if destination in VIEWS
        and destination not in PUBLIC
        else "dashboard"
    )


# ==================================================
# 8. CURRENT PAGE
# ==================================================

page = ss.page

# Apply existing NEXORA theme

theme.inject(page)


# ==================================================
# 9. SIDEBAR NAVIGATION
# ==================================================

if page not in PUBLIC:

    uid = session.user_id()

    try:
        stats = portfolio.summary(uid) if uid is not None else None
    except store.StoreError:
        stats = None

    sidebar(
        page,
        ws_name=f"{session.first_name() or 'My'}'s workspace",
        ws_sub=f"{stats['total'] if stats else 0} project(s)",
        stats=stats,
    )


# ==================================================
# 10. DISPLAY SELECTED PAGE
# ==================================================

if page in VIEWS:

    VIEWS[page]()

else:

    st.error("Page not found.")

    if st.button("Go to Dashboard"):

        ss.page = "dashboard"
        st.rerun()
