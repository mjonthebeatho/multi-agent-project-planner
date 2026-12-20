"""Dashboard screen."""
from __future__ import annotations

from datetime import date, datetime

import streamlit as st

from .. import data, portfolio, session
from ..components import H, esc, go, html, icon, page_header, spacer, stat_card, topbar

_TONES = {
    "purple": ("#EEEAFE", "#6D4FF3"),
    "blue": ("#E3F4FD", "#2AA7DC"),
    "green": ("#E1F5EC", "#1E9A6B"),
}
_STATUS = {
    "progress": ("#ECE8FE", "#5A3CD6", "#6D4FF3"),
    "ready": ("#ECE8FE", "#5A3CD6", "#D9D9EA"),
    "done": ("#E1F5EC", "#1E8E62", "#1E9A6B"),
}


def _greeting() -> str:
    h = datetime.now().hour
    return "Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening"


def _project_rows(projects: list[dict]) -> str:
    rows = ""
    for p in projects:
        bg, fg = _TONES[p["tone"]]
        sbg, sfg, bar = _STATUS[p["kind"]]
        rows += f"""
        <div style="display:grid;grid-template-columns:1fr 150px 190px 30px;align-items:center;padding:14px 0;border-top:1px solid #F0F0F6">
          <div style="display:flex;gap:14px;align-items:center">
            <div style="width:38px;height:38px;border-radius:11px;background:{bg};color:{fg};display:flex;align-items:center;justify-content:center">{icon(p["icon"], 18)}</div>
            <div><div style="font-weight:600;font-size:14px">{esc(p["name"])}</div><div style="color:#8B8EA8;font-size:12px;margin-top:2px">{esc(p["sub"])}</div></div>
          </div>
          <div><span style="background:{sbg};color:{sfg};font-size:11px;font-weight:600;padding:7px 14px;border-radius:8px">{p["status"]}</span></div>
          <div style="display:flex;align-items:center;gap:12px"><div style="flex:1;height:5px;background:#EEEEF6;border-radius:5px;overflow:hidden">
            <i style="display:block;width:{p["pct"]}%;height:100%;background:{bar};border-radius:5px"></i></div>
            <span style="font-size:12px;color:#6F7290;width:32px">{p["pct"]}%</span></div>
          <div style="color:#6F7290">{icon("arrow_ur", 16)}</div>
        </div>"""
    return rows


_ICONS = ["diamond", "wave", "bolt"]
_TONE_CYCLE = ["purple", "blue", "green"]


def _open(project_id: int, page: str) -> None:
    session.select_project(project_id)
    go(page)


def _rows_for(recent: list) -> list:
    rows = []
    for i, p in enumerate(recent):
        label, kind = portfolio.kind(p)
        sub = " · ".join(x for x in (p["project_type"], f'{p["duration_weeks"]} weeks',
                                     f'{p["team_size"]} members' if p["team_size"] else "") if x)
        rows.append({"name": p["title"], "sub": sub or "Project", "status": label, "kind": kind,
                     "pct": p["pct"], "icon": _ICONS[i % 3], "tone": _TONE_CYCLE[i % 3]})
    return rows


def _empty_projects() -> str:
    return H(f"""<div style="text-align:center;padding:46px 10px 30px"><div style="width:54px;height:54px;border-radius:16px;background:#EEEAFE;color:#6D4FF3;
      display:inline-flex;align-items:center;justify-content:center">{icon("diamond", 26)}</div>
      <div style="font-size:16px;font-weight:600;margin-top:18px">No projects yet</div>
      <div style="color:#8B8EA8;font-size:13px;margin-top:6px">Describe your first idea and your AI team will plan it.<br>Your projects are saved to your account.</div></div>""")


def _days(d, today) -> str:
    n = (d - today).days
    return "Today" if n == 0 else f"In {n} day{'s' if n != 1 else ''}" if n > 0 else f"{-n} day{'s' if n != -1 else ''} overdue"


def render() -> None:
    uid = session.user_id()
    topbar("dashboard")
    summ = portfolio.summary(uid)
    first = session.first_name()

    head, cta = st.columns([4, 1.25], vertical_alignment="bottom")
    with head:
        page_header("YOUR COMMAND CENTER", esc(f"{_greeting()}, {first}" if first else _greeting()),
                    "Big ideas deserve a clear next step. Let’s build yours.")
    with cta:
        st.button("Create New Project", key="dash_nx_plus_new", type="primary", on_click=go, args=("create",))

    spacer(14)
    c = st.columns(5)
    empty = summ["total"] == 0
    cards = [
        ("Total projects", f"{summ['total']}", "Saved to your account" if not empty else "Nothing created yet", "arrow_ur", False, None),
        ("Active projects", f"{summ['active']}", f"{summ['upcoming_count']} milestone(s) ahead" if not empty else "—", "list", False, None),
        ("Completed", f"{summ['completed']}", "All tasks done" if summ["completed"] else "None yet", "check", summ["completed"] > 0, None),
        ("Plans generated", f"{summ['plans']}", "Architecture + schedule", "spark", False, None),
        ("Overall progress", f"{summ['overall_pct']}%", f"{summ['done_tasks']} of {summ['total_tasks']} tasks", "cmd", False, summ["overall_pct"]),
    ]
    for col, (l, v, sub, ic, ok, bar) in zip(c, cards):
        with col:
            html(stat_card(l, v, sub, ic, ok, bar))

    spacer(10)
    with st.container(key="banner"):
        t, b = st.columns([2.7, 1], vertical_alignment="center")
        with t:
            html("""<div style="color:#9D8CFF;font-size:11px;font-weight:700;letter-spacing:.09em">TWO MINDS. ONE ROADMAP.</div>
            <div style="color:#fff;font-size:30px;font-weight:700;margin:14px 0 12px;letter-spacing:-.01em">Your next breakthrough starts with an idea.</div>
            <div style="color:#A7A9C4;font-size:14px">Let your architect and project manager connect the dots.</div>""")
        with b:
            st.button("Start a new plan", key="banner_nx_plus_plan", type="primary", on_click=go, args=("create",))

    spacer(4)
    left, right = st.columns([2.05, 1])
    with left:
        body = (_project_rows(_rows_for(summ["recent"])) if summ["recent"] else _empty_projects())
        html(f"""<div class="nx-card" style="min-height:342px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:22px">
          <div class="nx-h3">Recent projects</div></div>
          <div style="display:grid;grid-template-columns:1fr 150px 190px 30px;color:#9A9DB5;font-size:11px;letter-spacing:.06em;padding-bottom:12px">
            <span>PROJECT</span><span>STATUS</span><span>PROGRESS</span><span></span></div>
          {body}</div>""")
        b1, b2, _ = st.columns([1, 1, 2])
        if summ["recent"]:
            b1.button("View all projects →", key="dash_all_projects", type="tertiary", on_click=go, args=("projects",))
            b2.button("Open latest", key="dash_open_latest", type="tertiary", on_click=_open, args=(summ["recent"][0]["id"], "plan"))
        else:
            b1.button("Create your first project →", key="dash_first_project", type="tertiary", on_click=go, args=("create",))
    with right:
        team = ""
        for m in data.AI_TEAM:
            bg, fg = _TONES[m["tone"]]
            dot = "#1E9A6B"
            team += f"""<div style="display:flex;gap:16px;align-items:flex-start;margin-top:22px">
              <div style="width:44px;height:44px;border-radius:12px;background:{bg};color:{fg};font-weight:700;font-size:14px;display:flex;align-items:center;justify-content:center">{m["num"]}</div>
              <div><div style="font-weight:600;font-size:15px">{m["name"]}</div>
              <div style="color:#8B8EA8;font-size:12px;margin:3px 0 8px">{m["role"]}</div>
              <div style="color:#1E8E62;font-size:12px;display:flex;gap:6px;align-items:center"><i style="width:7px;height:7px;border-radius:50%;background:{dot};display:inline-block"></i>Ready to collaborate</div></div></div>"""
        html(f"""<div class="nx-card" style="min-height:342px"><div style="display:flex;justify-content:space-between;align-items:center">
          <div class="nx-h3">Your AI team</div><span style="background:#E1F5EC;color:#1E8E62;font-size:12px;font-weight:500;padding:7px 14px;border-radius:8px;display:flex;gap:7px;align-items:center">
          <i style="width:7px;height:7px;border-radius:50%;background:#1E9A6B;display:inline-block"></i>Online</span></div>{team}</div>""")

    spacer(2)
    today = date.today()
    nxt = summ["upcoming"]
    if nxt:
        m = nxt[0]
        with st.container(key="card_upnext"):
            a, d, p, link = st.columns([3.2, 1.0, 1.1, 1.5], vertical_alignment="center")
            with a:
                html(f"""<div style="color:#7B5CF0;font-size:11px;font-weight:700;letter-spacing:.09em">UP NEXT</div>
                <div style="font-size:20px;font-weight:700;margin:8px 0 6px">{esc(m["project"])} · {esc(m["name"])}</div>
                <div style="color:#8B8EA8;font-size:13px">Milestone {m["code"][1:]} &nbsp;/&nbsp; {m["status"]}</div>""")
            with d:
                html(f'<div style="font-size:17px;font-weight:600;letter-spacing:.02em">{m["label"].upper()}</div>')
            with p:
                late = m["date"] < today
                bg, fg = ("#FDE8E8", "#B42318") if late else ("#FDF1DD", "#B7791F")
                html(f'<span style="background:{bg};color:{fg};font-size:12px;font-weight:500;padding:8px 14px;border-radius:8px">{_days(m["date"], today)}</span>')
            with link:
                st.button("View timeline →", key="up_next_tl", type="tertiary", on_click=_open, args=(m["project_id"], "timeline"))
