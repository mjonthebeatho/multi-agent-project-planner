"""Weekly progress: submit the weekly report, update task statuses, browse history.

Only the project owner (team lead) can submit - enforced in ``store``.
"""
from __future__ import annotations

from datetime import date

import streamlit as st

from .. import portfolio, progress, session, store
from ..components import H, esc, go, html, no_project_state, page_header, spacer, stat_card, topbar

_CHIP = {"completed": ("#E1F5EC", "#1E8E62"), "in_progress": ("#ECE8FE", "#5A3CD6"),
         "not_started": ("#EEEFF5", "#6F7290"), "delayed": ("#FDE8E8", "#B42318")}


def _fmt(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%b} {d.day}"


def _selectors(tasks: list, prefix: str, as_of_week: int) -> dict:
    """One status dropdown per task, grouped by planned week. Returns {task_id: status}."""
    chosen, last_week = {}, None
    for t in tasks:
        if t["week"] != last_week:
            last_week = t["week"]
            st.markdown(f"**Week {t['week']}** · {esc(t.get('phase') or '')}")
        c1, c2, c3 = st.columns([4.2, 1.3, 1.7], vertical_alignment="center")
        eff = progress.effective_status(t, as_of_week)
        flag = " ⚠ overdue" if eff == "delayed" and t["status"] not in ("delayed", "completed") else ""
        c1.markdown(f"{esc(t['text'])}{flag}")
        c2.caption(f"Member {t['member']}" if t.get("member") else "—")
        chosen[t["id"]] = c3.selectbox(
            "Status", progress.STATUSES, index=progress.STATUSES.index(t["status"]),
            format_func=progress.LABELS.get, key=f"{prefix}_{t['id']}", label_visibility="collapsed")
    return chosen


def _rev() -> int:
    """Bumped after every save so task dropdowns restart from the database values."""
    return st.session_state.get("progress_rev", 0)


def _bump() -> None:
    st.session_state.progress_rev = _rev() + 1


def _changed(tasks: list, chosen: dict) -> dict:
    cur = {t["id"]: t["status"] for t in tasks}
    return {i: s for i, s in chosen.items() if cur[i] != s}


def _submit_tab(uid: int, loaded: dict) -> None:
    project, a, tasks = loaded["project"], loaded["analysis"], loaded["tasks"]
    pid, weeks = project["id"], project["duration_weeks"]
    default = max(1, min(a["current_week"], weeks))
    week = st.selectbox(
        "Reporting week", list(range(1, weeks + 1)), index=default - 1, key=f"wk_{pid}",
        format_func=lambda w: f"Week {w} · {_fmt(progress.week_dates(project['start_date'], w)[0].isoformat())} – "
                              f"{_fmt(progress.week_dates(project['start_date'], w)[1].isoformat())}")
    existing = store.get_weekly_update(uid, pid, week)
    if existing:
        st.info(f"A report for week {week} was submitted on {existing['submitted_at']} (revision {existing['revision']}). "
                "Submitting again saves a revision; the earlier version is kept.")
    later = st.checkbox("Also show tasks planned for later weeks", key=f"later_{pid}_{week}")
    shown = [t for t in tasks if t["week"] <= week or later]

    with st.form(f"report_form_{pid}_{week}"):
        st.markdown("##### Task status")
        st.caption("Set where every task stands this week. Overdue tasks that are not completed count as delayed.")
        chosen = _selectors(shown, f"tsk{_rev()}_{week}", week)
        st.markdown("##### Weekly report")
        challenges = st.text_area("Challenges and blockers", value=(existing or {}).get("challenges", ""), height=90)
        notes = st.text_area("Notes from the team lead", value=(existing or {}).get("notes", ""), height=90)
        goals = st.text_area("Goals for next week", value=(existing or {}).get("next_goals", ""), height=90)
        go_ = st.form_submit_button("Revise weekly report" if existing else "Submit weekly report", type="primary")
    if go_:
        try:
            store.submit_weekly_update(uid, pid, week, _changed(tasks, chosen), challenges, notes, goals,
                                       revise=bool(existing))
            _bump()
            st.session_state.progress_flash = f"Week {week} report saved."
            st.rerun()
        except store.StoreError as exc:
            st.error(str(exc))


def _board_tab(uid: int, loaded: dict) -> None:
    project, a, tasks = loaded["project"], loaded["analysis"], loaded["tasks"]
    pid = project["id"]
    view = st.radio("Show", ["Not completed", "Delayed", "All"], horizontal=True, key=f"board_{pid}")
    eff = a["effective"]
    shown = [t for t in tasks if view == "All" or (view == "Delayed" and eff[t["id"]] == "delayed")
             or (view == "Not completed" and t["status"] != "completed")]
    if not shown:
        st.caption("No tasks in this view.")
        return
    with st.form(f"board_form_{pid}_{view}"):
        chosen = _selectors(shown, f"tskb{_rev()}_{view[:3]}", a["current_week"])
        save = st.form_submit_button("Save task statuses", type="primary")
    if save:
        try:
            n = store.set_task_statuses(uid, pid, _changed(tasks, chosen))
            _bump()
            st.session_state.progress_flash = f"{n} task status(es) saved."
            st.rerun()
        except store.StoreError as exc:
            st.error(str(exc))


def _history_tab(uid: int, loaded: dict) -> None:
    reports, tasks = loaded["reports"], {t["id"]: t for t in loaded["tasks"]}
    if not reports:
        st.caption("No weekly reports yet. Submit the first one in the “Weekly report” tab.")
        return
    pid = loaded["project"]["id"]
    for r in reports:
        with st.expander(f"Week {r['week']} · {_fmt(r['period_start'])} – {_fmt(r['period_end'])} · "
                         f"planned {r['planned_pct']}% / actual {r['actual_pct']}%", expanded=(r is reports[0])):
            chips = "".join(
                f'<span style="background:{_CHIP[k][0]};color:{_CHIP[k][1]};font-size:12px;font-weight:600;padding:7px 13px;border-radius:9px">{len(r[k])} {lbl}</span>'
                for k, lbl in (("completed", "completed"), ("in_progress", "in progress"), ("not_started", "not started"), ("delayed", "delayed")))
            html(f'<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px">{chips}</div>'
                 f'<div style="color:#8B8EA8;font-size:12px">Submitted {esc(r["submitted_at"])} · revision {r["revision"]}</div>')
            for key, title in (("completed", "Completed"), ("in_progress", "In progress"), ("delayed", "Delayed"), ("not_started", "Not started")):
                names = [tasks[i]["text"] for i in r[key] if i in tasks]
                if names:
                    st.markdown(f"**{title} ({len(names)})**")
                    st.markdown("\n".join(f"- {esc(n[:140])}" for n in names[:25]) + (f"\n- … and {len(names) - 25} more" if len(names) > 25 else ""))
            for label, val in (("Challenges and blockers", r["challenges"]), ("Team lead notes", r["notes"]), ("Goals for next week", r["next_goals"])):
                if val:
                    st.markdown(f"**{label}**")
                    st.text(val)
            if r["revision"] > 1:
                old = store.list_report_revisions(uid, pid, r["week"])
                st.caption("Earlier versions: " + ", ".join(f"rev {o['revision']} (replaced {o['replaced_at'][:10]})" for o in old))


def render() -> None:
    uid = session.user_id()
    topbar("progress")
    project = session.project_switcher("progress")
    if project is None:
        no_project_state()
        return
    loaded = portfolio.load(uid, project["id"])
    a = loaded["analysis"]

    head, cta = st.columns([4, 1.1], vertical_alignment="bottom")
    with head:
        page_header(esc(project["title"].upper()) + " / TEAM LEAD", "Weekly progress",
                    "Report where every task stands. Actual progress is calculated from task statuses.")
    with cta:
        st.button("Open timeline", key="wp_tl", type="primary", on_click=go, args=("timeline",))

    flash = st.session_state.pop("progress_flash", None)
    if flash:
        st.success(flash)

    spacer(8)
    c = st.columns(4)
    cards = [("Actual progress", f"{a['actual_pct']}%", f"{a['done_tasks']} of {a['total_tasks']} tasks", "check", False, a["actual_pct"]),
             ("Planned progress", f"{a['planned_pct']}%", "Original AI schedule, today", "list", False, a["planned_pct"]),
             ("Delayed tasks", f"{a['counts']['delayed']}", progress.HEALTH_TEXT[a["health"]], "bolt", a["counts"]["delayed"] == 0, None),
             ("Reports submitted", f"{a['reports_submitted']}", f"of {project['duration_weeks']} weeks", "spark", False, None)]
    for col, (l, v, s, ic, ok, bar) in zip(c, cards):
        with col:
            html(stat_card(l, v, s, ic, ok, bar))

    spacer(10)
    t1, t2, t3 = st.tabs(["Weekly report", "Task board", "Report history"])
    with t1:
        _submit_tab(uid, loaded)
    with t2:
        _board_tab(uid, loaded)
    with t3:
        _history_tab(uid, loaded)
