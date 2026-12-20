"""Profile page: view and update the logged-in user's name and email."""
import streamlit as st

from .. import auth, session
from ..components import esc, field_label, html, page_header, topbar


def render():
    uid = session.user_id()
    if uid is None:  # app.py already guards this; belt and braces
        st.session_state.page = "login"
        return

    topbar("profile")
    page_header("ACCOUNT", "Profile", "View and update the name and email address of your NEXORA AI account.")
    session.show_flash()

    record = auth.get_user(uid)
    if record is None:
        st.error("Your account could not be found. Please log in again.")
        st.button("Log out", key="profile_logout", on_click=session.logout)
        return

    with st.container(key="card_profile"):
        html('<div class="nx-h3">Account details</div>')
        with st.form("profile_form"):
            field_label("Full name")
            name = st.text_input("Full name", value=record["name"], key="prof_name",
                                 label_visibility="collapsed", placeholder="Your full name")
            field_label("Email address")
            email = st.text_input("Email address", value=record["email"], key="prof_email",
                                  label_visibility="collapsed", placeholder="you@example.com")
            saved = st.form_submit_button("Save changes", type="primary")

        if saved:
            if name.strip() == record["name"] and email.strip().lower() == record["email"]:
                st.info("No changes to save.")
            else:
                ok, message = auth.update_profile(uid, name, email)
                if ok:
                    session.refresh_user()
                    session.set_flash("success", message)
                    st.rerun()  # redraw the sidebar with the new name / email
                else:
                    st.error(message)
