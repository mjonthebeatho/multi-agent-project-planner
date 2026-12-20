"""Settings page: account information, password, session."""
import streamlit as st

from .. import auth, session
from ..components import esc, field_label, go, html, page_header, topbar


def _account_card(uid: int) -> None:
    record = auth.get_user(uid) or {"name": "", "email": ""}
    with st.container(key="card_account"):
        html('<div class="nx-h3">Account information</div>')
        html(f"""<div class="nx-kv"><span>Full name</span><b>{esc(record["name"])}</b>
        <span>Email</span><b>{esc(record["email"])}</b></div>""")
        st.button("Edit profile", key="settings_edit_profile", on_click=go, args=("profile",))


def _password_card(uid: int) -> None:
    with st.container(key="card_password"):
        html('<div class="nx-h3">Change password</div>')
        with st.form("change_password_form", clear_on_submit=True):
            field_label("Current password")
            old = st.text_input("Current password", type="password", key="pw_old",
                                label_visibility="collapsed", placeholder="Your current password")
            field_label("New password")
            new = st.text_input("New password", type="password", key="pw_new",
                                label_visibility="collapsed", placeholder="At least 8 characters")
            confirm = st.text_input("Confirm new password", type="password", key="pw_confirm",
                                    label_visibility="collapsed", placeholder="Re-enter the new password")
            submitted = st.form_submit_button("Update password", type="primary")

        if submitted:
            if not old or not new or not confirm:
                st.error("Please fill in all password fields.")
            elif new != confirm:
                st.error("New passwords do not match.")
            elif old == new:
                st.error("Choose a password different from the current one.")
            else:
                ok, message = auth.change_password(uid, old, new)
                (st.success if ok else st.error)(message)


def _session_card() -> None:
    with st.container(key="card_session"):
        html('<div class="nx-h3">Session</div>')
        html(f'<p class="nx-sub" style="margin:8px 0 14px;font-size:14px">Signed in as <b>{esc(session.user_email())}</b>. '
             'Logging out only ends this session; your projects and reports stay saved in your account.</p>')
        st.button("Log out", key="settings_logout", on_click=session.logout)


def render():
    uid = session.user_id()
    if uid is None:
        st.session_state.page = "login"
        return

    topbar("settings")
    page_header("ACCOUNT", "Settings", "Manage your account information, password and session.")
    session.show_flash()
    _account_card(uid)
    _password_card(uid)
    _session_card()
