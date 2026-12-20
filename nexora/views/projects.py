"""My projects: list, open, rename, move start date, delete (own projects only)."""
from __future__ import annotations

from datetime import date

import streamlit as st

from .. import portfolio, session, store
from ..components import H, esc, go, html, icon, page_header, spacer, topbar

_STATUS = {"done": ("#E1F5EC", "#1E8E62", "#1E9A6B"), "progress": ("#ECE8FE", "#5A3CD6", "#6D4FF3"),
           "ready": ("#EEEFF5", "#6F7290", "#D9D9EA")}


def _open(pid: int, page: str) -> None:
    session.select_project(pid)
    go(page)


def _card(p: dict) -> str:
    label, kind = portfolio.kind(p)
    bg, fg, bar = _STATUS[kind]
    meta = " · ".join(x for x in (esc(p["project_type"]), f'{p["duration_weeks"]} weeks',
                                  f'{p["team_size"]} members' if p["team_size"] else "",
                                  f'starts {p["start_date"]:%b} {p["start_date"].day}',
                                  f'created {esc(p["created_at"][:10])}') if x)
    return H(f"""<div class="nx-card" style="padding:20px 24px;min-height:0;margin-bottom:6px">
      <div style="display:grid;grid-template-columns:1fr 130px 230px;gap:20px;align-items:center">
        <div style="display:flex;gap:14px;align-items:center"><div style="width:42px;height:42px;border-radius:12px;background:#EEEAFE;color:#6D4FF3;display:flex;align-items:center;justify-content:center">{icon("diamond", 20)}</div>
          <div><div style="font-weight:600;font-size:15px">{esc(p["title"])}</div><div style="color:#8B8EA8;font-size:12px;margin-top:3px">{meta}</div></div></div>
        <div><span style="background:{bg};color:{fg};font-size:11px;font-weight:600;padding:7px 14px;border-radius:8px">{label}</span></div>
        <div><div style="display:flex;justify-content:space-between;font-size:11.5px;color:#6F7290"><span>{p["completed_tasks"]} of {p["total_tasks"]} tasks</span><span>{p["pct"]}%</span></div>
          <div style="height:5px;background:#EEEEF6;border-radius:5px;margin-top:7px;overflow:hidden"><i style="display:block;height:100%;width:{p["pct"]}%;background:{bar};border-radius:5px"></i></div></div>
      </div></div>""")


def _manage(uid: int, p: dict) -> None:
    pid = p["id"]
    with st.expander("Manage project"):
        name = st.text_input("Project name", value=p["title"], key=f"pj_name_{pid}")
        start = st.date_input("Calendar start date (week 1)", value=p["start_date"], key=f"pj_start_{pid}")
        st.caption("Changing the start date moves the calendar only. The AI-generated plan and its weeks stay exactly as generated.")
        if st.button("Save changes", key=f"pj_save_{pid}"):
            try:
                store.update_project(uid, pid, title=name, start_date=start)
                st.session_state.projects_flash = "Project updated."
                st.rerun()
            except store.StoreError as exc:
                st.error(str(exc))
        st.divider()
        sure = st.checkbox("I understand this permanently deletes the project, its plan and all progress reports.",
                           key=f"pj_sure_{pid}")
        if st.button("Delete project", key=f"pj_del_{pid}", disabled=not sure):
            try:
                store.delete_project(uid, pid)
                if st.session_state.get("current_project_id") == pid:
                    session.select_project(None)
                st.session_state.projects_flash = "Project deleted."
                st.rerun()
            except store.StoreError as exc:
                st.error(str(exc))


def render() -> None:
    uid = session.user_id()
    topbar("projects")
    head, cta = st.columns([4, 1.25], vertical_alignment="bottom")
    with head:
        page_header("YOUR WORKSPACE", "My projects", "Every plan your AI team generated is saved to your account.")
    with cta:
        st.button("Create New Project", key="pj_new", type="primary", on_click=go, args=("create",))

    flash = st.session_state.pop("projects_flash", None)
    if flash:
        st.success(flash)

    projects = store.list_projects(uid)
    spacer(10)
    if not projects:
        html(f"""<div class="nx-card" style="text-align:center;padding:60px 20px"><div style="width:54px;height:54px;border-radius:16px;background:#EEEAFE;color:#6D4FF3;display:inline-flex;align-items:center;justify-content:center">{icon("diamond", 26)}</div>
          <div style="font-size:17px;font-weight:600;margin-top:18px">You have no projects yet</div>
          <div style="color:#8B8EA8;font-size:13px;margin-top:6px">Create your first project and it will appear here.</div></div>""")
        return

    for p in projects:
        html(_card(p))
        a, b, c, _ = st.columns([1, 1, 1.2, 3])
        a.button("Project plan", key=f"pj_plan_{p['id']}", on_click=_open, args=(p["id"], "plan"))
        b.button("Timeline", key=f"pj_tl_{p['id']}", on_click=_open, args=(p["id"], "timeline"))
        c.button("Weekly progress", key=f"pj_pr_{p['id']}", type="primary", on_click=_open, args=(p["id"], "progress"))
        _manage(uid, p)
        spacer(10)
