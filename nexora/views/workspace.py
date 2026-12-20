"""AI workspace screen: live Architect -> Project Manager handoff."""
from __future__ import annotations

import time
from html import escape as esc

import streamlit as st

from .. import backend, data, session, store
from ..components import H, go, html, icon, spacer, topbar

# Stage 0: architect working · 1: handoff · 2: PM working · 3: finished


def _mmss(sec: float) -> str:
    return f"{int(sec // 60):02d}:{int(sec % 60):02d}"


def _item(text: str, state: str) -> str:
    if state == "done":
        mark, color = '<span style="color:#9EA3D0;width:16px">✓</span>', "#D6D9F2"
    elif state == "active":
        mark, color = '<span style="color:#5CC8F5;width:16px">○</span>', "#5CC8F5"
    else:
        mark, color = '<span style="color:#7E83B5;width:16px">○</span>', "#8F93BF"
    return f'<div style="display:flex;gap:10px;font-size:14px;color:{color};margin-top:16px">{mark}{text}</div>'


def _agent(num: str, name: str, status: str, items: list[tuple[str, str]], tone: str) -> str:
    border, tile, tcol = (("#4C3FA8", "#3A2D82", "#CDBEFF") if tone == "a" else ("#2D6FA3", "#154563", "#7FD6FF"))
    lab = "#A99BFF" if tone == "a" else "#5CC8F5"
    st_map = {"Complete": ("#1C4A40", "#5BE0AE", "✓ "), "Processing": ("#164661", "#5CC8F5", "○ "),
              "Waiting": ("#2A2E5E", "#8F93BF", "○ ")}
    sbg, sfg, sm = st_map[status]
    return f"""
    <div style="background:#1C2150;border:1px solid {border};border-radius:20px;padding:24px 24px 26px;min-height:306px">
      <div style="display:flex;gap:16px;align-items:center">
        <div style="width:48px;height:48px;border-radius:14px;background:{tile};color:{tcol};display:flex;align-items:center;justify-content:center">{icon("spark", 24)}</div>
        <div><div style="color:{lab};font-size:10px;font-weight:600;letter-spacing:.08em">AGENT {num}</div>
        <div style="color:#fff;font-size:21px;font-weight:700;margin-top:3px">{name}</div></div></div>
      <span style="display:inline-block;margin:22px 0 4px;background:{sbg};color:{sfg};font-size:11px;font-weight:500;padding:7px 12px;border-radius:7px">{sm}{status}</span>
      {''.join(_item(t, s) for t, s in items)}
    </div>"""


def _panel(stage: int, counts: dict, brief_name: str) -> str:
    a_done = stage >= 1
    a_items = [(f"System architecture", "done" if a_done else "active"),
               (f"Database schema · {counts['entities']} entities", "done" if a_done else "pending"),
               (f"Technology stack · {counts['tools']} tools", "done" if a_done else "pending"),
               (f"Core modules · {counts['modules']} defined", "done" if a_done else "pending")]
    pm_states = {0: ["pending"] * 4, 1: ["active", "pending", "pending", "pending"],
                 2: ["done", "done", "active", "pending"], 3: ["done"] * 4}[stage]
    pm_labels = ["Architecture received", f"{counts['tasks']} tasks scoped",
                 counts.get("pm_msg") or f"Building {counts['weeks']}-week schedule",
                 "Aligning deadlines & milestones"]
    a_status = "Complete" if a_done else "Processing"
    pm_status = {0: "Waiting", 1: "Processing", 2: "Processing", 3: "Complete"}[stage]
    prog = {0: 14, 1: 52, 2: 85, 3: 100}[stage]
    if stage == 2 and counts.get("pm_frac") is not None:
        prog = 55 + int(40 * counts["pm_frac"])
    pill = {0: "WAITING FOR ARCHITECTURE", 1: "CONTEXT TRANSFERRED", 2: "CONTEXT TRANSFERRED", 3: "CONTEXT TRANSFERRED"}[stage]
    foot = {0: "ARCHITECT AT WORK", 1: "AGENT HANDOFF IN PROGRESS", 2: "AGENT HANDOFF COMPLETE", 3: "PLAN COMPLETE"}[stage]
    foot_col = "#5BE0C3" if stage >= 2 else "#8F93BF"
    blob_anim = "animation:nxmove 1.2s ease-in-out infinite alternate;" if stage == 1 else ""
    blob_left = "left:0;" if stage == 1 else "left:calc(50% - 18px);" if stage >= 2 else "left:0;opacity:.35;"
    return H(f"""
    <style>@keyframes nxmove{{from{{left:0}}to{{left:calc(100% - 36px)}}}}
    .nx-grid{{background-image:linear-gradient(rgba(120,130,220,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(120,130,220,.07) 1px,transparent 1px);background-size:50px 50px;}}</style>
    <div style="background:#0F1230;border-radius:26px;padding:26px 28px 24px">
      <div style="display:flex;justify-content:space-between;color:#8F93BF;font-size:11px;letter-spacing:.06em;margin-bottom:18px">
        <span>INTELLIGENCE IN MOTION</span><span style="letter-spacing:.02em">Shared context • {esc(brief_name)} brief</span></div>
      <div class="nx-grid" style="border:1px solid #1B2050;border-radius:6px;padding:16px;display:grid;grid-template-columns:1fr 250px 1fr;gap:0;align-items:center">
        {_agent("01", "Software Architect", a_status, a_items, "a")}
        <div style="padding:0 0 0 0;text-align:center">
          <div style="color:#C9CDF0;font-size:10px;letter-spacing:.08em;text-align:left;margin:0 0 14px 32px">ARCHITECTURE.JSON</div>
          <div style="position:relative;height:3px;background:#2D3375;margin:0 0 30px 0"><span style="position:absolute;top:-4px;{blob_left}{blob_anim}width:36px;height:11px;border-radius:8px;background:#3FB5FF;box-shadow:0 0 14px #3FB5FF"></span></div>
          <div style="display:inline-block;background:#2A2A5C;color:#CFC8FF;font-size:10px;font-weight:600;letter-spacing:.06em;padding:11px 18px;border-radius:999px">→ {pill}</div>
          <div style="color:#8F93BF;font-size:12px;margin-top:18px">One context. No lost decisions.</div></div>
        {_agent("02", "Project Manager", pm_status, list(zip(pm_labels, pm_states)), "p")}
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:20px;font-size:11px;letter-spacing:.06em">
        <span style="color:{foot_col}">{foot}</span>
        <span style="display:flex;align-items:center;gap:18px;color:#A7ABD0;letter-spacing:0;font-size:12px">Overall progress
        <span style="width:188px;height:5px;border-radius:5px;background:#2B3068;display:inline-block;overflow:hidden"><i style="display:block;height:100%;width:{prog}%;background:#6D4FF3;border-radius:5px"></i></span></span></div>
    </div>""")


def _log(rows: list[tuple[str, str, str, str]]) -> str:
    col = {"a": "#6D4FF3", "s": "#5A5D7E", "p": "#1B9FC9"}
    body = "".join(
        f"""<div style="display:grid;grid-template-columns:62px 170px 1fr;font-size:12.5px;padding:10px 0;align-items:baseline">
        <span style="color:#9A9DB5">{t}</span><span style="color:{col[k]};font-weight:500">{who}</span><span style="color:#6F7290">{esc(msg)}</span></div>"""
        for t, who, k, msg in rows[-8:])  # long runs: show the latest steps only
    return H(f"""<div class="nx-card" style="padding:26px 26px 22px;min-height:232px">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
      <div class="nx-h3" style="font-size:18px">Execution activity</div><span style="color:#6D4FF3;font-size:11px;font-weight:700;letter-spacing:.07em;margin-right:46px">LIVE LOG</span></div>{body}</div>""")


def _blueprint(counts: dict, stage: int) -> str:
    msg = {3: "Plan complete. Your roadmap is ready to review."}.get(stage, "Architecture complete. Finalizing your schedule." if stage >= 1 else "Designing your architecture…")
    def cell(v, l):
        return f'<div><div style="font-size:34px;font-weight:700;letter-spacing:-.01em">{v}</div><div style="color:#8B8EA8;font-size:12px;margin-top:6px">{l}</div></div>'
    return H(f"""<div class="nx-h3" style="font-size:19px;font-weight:700;margin:0 0 26px">Your blueprint is taking shape</div>
      <div style="display:flex;gap:46px">{cell(counts['modules'], "Modules")}{cell(counts['tasks'], "Tasks")}{cell(counts['weeks'], "Weeks")}</div>
      <div style="color:#7C7F9A;font-size:13px;margin:22px 0 20px">{msg}</div>""")


def _counts(source: dict | None, weeks: int | None = None) -> dict:
    """Numbers shown in the panel. ``source`` is an architect payload or a final plan.

    With no source and a live run (``weeks`` given) unknown values show as an
    en dash instead of borrowing numbers from the demo plan.
    """
    if not source and weeks is not None:
        return {"entities": "–", "tools": "–", "modules": "–", "tasks": "–", "weeks": weeks}
    src = source or data.ORBIT_PLAN
    mods = src.get("modules") if source else data.ORBIT_PLAN["modules"]
    mods = mods or []
    if "task_count" in src:
        tasks = src["task_count"] if src["task_count"] is not None else "–"
    else:
        tasks = sum(m.get("tasks", 4) for m in mods)
    live = bool(source) and src.get("source") != "demo"
    return {
        "entities": len(src.get("schema", [])) if live else len(src.get("schema") or data.ORBIT_PLAN["schema"]),
        "tools": len(src.get("tech_stack", [])) if live else len(src.get("tech_stack") or data.ORBIT_PLAN["tech_stack"]),
        "modules": len(mods),
        "tasks": tasks,
        "weeks": src.get("weeks", 6),
    }


def _short(title: str) -> str:
    return title.upper().replace(" — ", " / ").replace(" - ", " / ")


def _save_project(run: dict, plan: dict) -> int:
    """Persist the generated project for the logged-in user and open it."""
    pid = store.create_project(session.user_id(), run, plan)
    session.select_project(pid)
    return pid


def render() -> None:
    ss = st.session_state
    topbar("ai")
    run = ss.pop("pending_run", None)
    title = (run or {}).get("title") or (ss.get("workspace") or {}).get("title") or "Your project"

    ph_head = st.empty()

    def head(stage: int, t: str) -> None:
        done = stage >= 3
        pill = ('<span style="background:#E1F5EC;color:#1E8E62;font-size:11px;font-weight:700;letter-spacing:.07em;padding:11px 18px;border-radius:999px;display:inline-flex;gap:8px;align-items:center"><i style="width:7px;height:7px;border-radius:50%;background:#1E9A6B"></i>PLAN READY</span>'
                if done else
                '<span style="background:#E3F4FD;color:#1B8CB8;font-size:11px;font-weight:700;letter-spacing:.07em;padding:11px 18px;border-radius:999px;display:inline-flex;gap:8px;align-items:center"><i style="width:7px;height:7px;border-radius:50%;background:#1B9FC9"></i>AGENTS AT WORK</span>')
        html(f"""<div style="display:flex;justify-content:space-between;align-items:flex-start;margin-top:-4px">
          <div><div class="nx-eyebrow">{esc(_short(t))}</div><div class="nx-h1">Two agents. One shared vision.</div>
          <p class="nx-sub">Watch technical intelligence turn into an actionable project roadmap.</p></div>{pill}</div>""", ph_head)

    spacer(6)
    ph_panel = st.empty()
    spacer(2)
    left, right = st.columns([1.62, 1])
    with left:
        ph_log = st.empty()
    with right:
        with st.container(key="card_blueprint"):
            ph_stats = st.empty()
            ph_btn = st.empty()
    html('<div style="color:#8B8EA8;font-size:13px;margin-top:14px">Your project is saved to your account automatically when the plan is ready.</div>')

    def paint(stage, counts, log, t):
        head(stage, t)
        ph_panel.markdown(_panel(stage, counts, t.split(" — ")[0]), unsafe_allow_html=True)
        ph_log.markdown(_log(log), unsafe_allow_html=True)
        ph_stats.markdown(_blueprint(counts, stage), unsafe_allow_html=True)

    def button(enabled: bool):
        if enabled:
            ph_btn.button("View project plan", key="bp_nx_rt", type="primary", on_click=go, args=("plan",))
        else:
            ph_btn.markdown(H('<div style="height:48px;border-radius:12px;background:#C9BFF8;color:#fff;font-weight:600;font-size:15px;'
                              'display:flex;align-items:center;justify-content:space-between;padding:0 22px">View project plan<span>→</span></div>'),
                            unsafe_allow_html=True)

    if not run:
        w = ss.get("workspace")
        if w:
            paint(3, w["counts"], w["log"], w["title"]); button(True)
        else:
            ph_head.empty(); ph_panel.empty(); ph_log.empty(); ph_stats.empty(); ph_btn.empty()
            html("""<div class="nx-card" style="padding:34px 32px"><div class="nx-h3">No generation in progress</div>
              <div style="color:#8B8EA8;font-size:13.5px;margin-top:10px">Describe a project and your two AI agents will design and plan it.
              Everything they generate is saved to your account automatically.</div></div>""")
            c1, c2, _ = st.columns([1, 1, 3])
            c1.button("Create a project", key="ws_empty_create", type="primary", on_click=go, args=("create",))
            c2.button("My projects", key="ws_empty_projects", on_click=go, args=("projects",))
        return

    # ------------------------------------------------------------------ live run
    # hide the previous page's leftover elements while the agents work
    st.markdown('<style>[data-stale="true"]{display:none !important}</style><i class="nx-hide"></i>', unsafe_allow_html=True)
    t0 = time.time()
    log: list[tuple[str, str, str, str]] = []
    try:
        weeks_hint = int(run.get("duration_weeks", 6))
    except (TypeError, ValueError):
        weeks_hint = 6
    counts = _counts(None, weeks_hint)
    paint(0, counts, log, title); button(False)

    def stamp(who: str, kind: str, msg: str) -> None:
        log.append((_mmss(time.time() - t0), who, kind, msg))

    final = None
    try:
        for ev, payload in backend.run_pipeline(run):
            if ev == "architect_start":
                stamp("Software Architect", "a", "Analyzing project brief and product scope...")
                paint(0, counts, log, title)
            elif ev == "architect_done":
                if payload:
                    counts = _counts(payload)
                stamp("Software Architect", "a",
                      f"Published architecture: {counts['tools']} technologies, {counts['entities']} entities, "
                      f"{counts['modules']} modules.")
                paint(1, counts, log, title)
            elif ev == "handoff":
                stamp("System handoff", "s", f"Shared {counts['modules']} modules with Project Manager.")
                paint(1, counts, log, title)
            elif ev == "pm_start":
                if payload:
                    counts = {**counts, "tasks": payload["tasks"], "weeks": payload["weeks"]}
                stamp("Project Manager", "p", f"Scheduling {counts['tasks']} tasks across {counts['weeks']} delivery weeks...")
                paint(2, counts, log, title)
            elif ev == "progress":
                total = max(payload["total"], 1)
                counts = {**counts, "pm_frac": payload["done"] / total, "pm_msg": payload["message"]}
                stamp("Project Manager", "p", payload["message"] + ("" if payload["done"] >= payload["total"] else "..."))
                paint(2, counts, log, title)
            elif ev == "pm_done":
                counts = {**counts, "pm_frac": 1.0}
            elif ev == "done":
                final = payload
    except backend.PipelineError as exc:
        who = {"architect": "Software Architect", "project_manager": "Project Manager"}.get(exc.stage, "Pipeline")
        stamp(who, "s", f"Failed: {exc}")
        paint(0 if exc.stage != "project_manager" else 2, counts, log, title)
        ph_head.empty()
        ph_btn.empty()
        st.error(f"**The agents could not finish this plan.** {exc}")
        st.caption("Nothing was saved and no placeholder plan was substituted. Check that Ollama is running "
                   "and the model is installed (see the README), then try again.")
        st.button("Back to project brief", key="ws_err_back", on_click=go, args=("create",))
        return
    except Exception as exc:  # unexpected failure
        st.error(f"The agents could not finish this plan: {exc}")
        return

    if final is None:
        st.error("The agents stopped before delivering a plan. Please try again.")
        return

    plan = final["plan"]
    counts = _counts(plan)
    stamp("Project Manager", "p", "Published delivery schedule and milestones.")
    paint(3, counts, log, plan["title"])
    ss.workspace = {"counts": counts, "log": log, "title": plan["title"]}
    try:
        _save_project(run, plan)
    except store.StoreError as exc:
        from services.blueprint import plan_to_markdown
        st.error(f"The plan was generated but could NOT be saved: {exc}")
        st.download_button("Download the generated blueprint (.md)", data=plan_to_markdown(plan),
                           file_name="nexora_project_blueprint.md", mime="text/markdown", key="ws_unsaved_dl")
        return
    button(True)

    val = plan.get("validation") or {}
    if final["issues"]:
        st.warning("Validation notes:\n\n" + "\n".join(f"- {i}" for i in final["issues"]))
    for note in val.get("notes", []):
        st.info(note)
    if val.get("repairs"):
        with st.expander(f"Model answers replaced by fallbacks ({len(val['repairs'])})"):
            st.caption("These parts of the plan were NOT written by the model. Everything else is model output.")
            for r in val["repairs"]:
                st.write(f"- {r}")
    if plan.get("source") == "demo":
        st.toast("Demo mode (NEXORA_BACKEND=demo) — showing the Orbit example plan.", icon="ℹ️")
