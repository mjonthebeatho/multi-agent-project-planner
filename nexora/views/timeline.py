"""Timeline screen: delivery roadmap (Gantt) and milestones."""
from __future__ import annotations

import streamlit as st

from .. import portfolio, progress, session
from ..components import H, esc, go, html, icon, no_project_state, spacer, topbar

_BAR = {
    "complete": ("#DDF3EA", "#1E8E62"),
    "progress": ("#E5DFFD", "#5A3CD6"),
    "next": ("#DDF0FB", "#1B8CB8"),
    "scheduled": ("#E9EAF1", "#7A7D96"),
    "delayed": ("#FDE8E8", "#B42318"),
}
# darker fill drawn inside the planned (light) bar = ACTUAL completion
_FILL = {"complete": "#1E9A6B", "progress": "#6D4FF3", "next": "#1B9FC9", "scheduled": "#9A9DB5", "delayed": "#E5484D"}


def _bar_text(r: dict) -> str:
    if r["status"] == "complete":
        return "✓ Complete"
    if r["status"] in ("progress", "delayed"):
        extra = f' · {r["delayed"]} delayed' if r.get("delayed") else ""
        return f'{r["pct"]}%{extra}'
    return f'{r.get("tasks", 4)} tasks'


def _gantt(s: dict) -> str:
    n = s["weeks"]
    cols = f"270px repeat({n}, 1fr)"
    head = '<div style="padding:18px 22px;color:#9A9DB5;font-size:10.5px;font-weight:600;letter-spacing:.07em">MODULE / DEADLINE</div>'
    for w in s["week_cols"]:
        col = "#6D4FF3" if w["current"] else "#8B8EA8"
        wt = 700 if w["current"] else 600
        head += (f'<div style="padding:18px 0 14px 22px;border-left:1px solid transparent"><div style="color:{col};font-size:10.5px;font-weight:{wt};letter-spacing:.07em">{w["label"]}</div>'
                 f'<div style="color:#8B8EA8;font-size:10.5px;margin-top:9px">{w["range"]}</div></div>')
    body = ""
    for r in s["rows"]:
        bg, fg = _BAR[r["status"]]
        cells = "".join('<div style="border-left:1px solid #EFEFF6;grid-row:1"></div>' for _ in range(n))
        fill = _FILL[r["status"]]
        bar = (f'<div title="Planned weeks {r["start_week"]}-{r["end_week"]} · actual {r["pct"]}% complete" '
               f'style="grid-row:1;grid-column:{r["start_week"] + 1} / {r["end_week"] + 2};margin:0 8px;align-self:center;'
               f'height:28px;background:{bg};color:{fg};border-radius:8px;font-size:11px;font-weight:600;padding:0 14px;'
               f'display:flex;align-items:center;position:relative;z-index:1;overflow:hidden">'
               f'<i style="position:absolute;left:0;top:0;bottom:0;width:{r["pct"]}%;background:{fill};opacity:.3"></i>'
               f'<span style="position:relative">{_bar_text(r)}</span></div>')
        body += (f'<div style="display:grid;grid-template-columns:{cols};height:46px;border-top:1px solid #EFEFF6">'
                 f'<div style="padding:0 22px;display:flex;flex-direction:column;justify-content:center;grid-row:1">'
                 f'<span style="font-size:13px;font-weight:600">{esc(r["name"])}</span>'
                 f'<span style="font-size:10.5px;color:#8B8EA8;margin-top:3px">{r["deadline_label"]} · {r["done"]}/{r.get("tasks", 4)} tasks</span></div>'
                 f'{cells}{bar}</div>')
    marker = ""
    if s["today_frac"] is not None:
        left = f"calc(270px + (100% - 270px) * {s['today_frac']:.4f})"
        today_txt = f"{s['today']:%b} {s['today'].day}".upper()
        marker = (f'<div style="position:absolute;top:70px;bottom:0;left:{left};width:2px;background:#6D4FF3;z-index:3"></div>'
                  f'<div style="position:absolute;bottom:-16px;left:{left};transform:translateX(-50%);background:#6D4FF3;color:#fff;font-size:10px;'
                  f'font-weight:600;letter-spacing:.04em;padding:8px 16px;border-radius:7px;z-index:4">{today_txt}</div>')
    legend = "".join(f'<span style="display:flex;gap:7px;align-items:center"><i style="width:7px;height:7px;border-radius:50%;background:{c};display:inline-block"></i>{t}</span>'
                     for t, c in (("Completed", "#1E9A6B"), ("In progress", "#6D4FF3"), ("Delayed", "#E5484D"), ("Scheduled", "#9A9DB5")))
    return H(f"""<div class="nx-card" style="padding:0;overflow:visible">
      <div style="display:flex;justify-content:space-between;align-items:center;padding:24px 22px 20px">
        <div class="nx-h3" style="font-size:19px">Delivery roadmap</div>
        <div style="display:flex;gap:34px;color:#6F7290;font-size:11px;align-items:center;margin-right:24px">{legend}<span style="color:#8B8EA8;margin-left:14px">Light bar = planned · shaded = actual</span></div></div>
      <div style="position:relative;padding-bottom:0"><div style="display:grid;grid-template-columns:{cols};background:#F8F8FC">{head}</div>{body}{marker}</div>
      <div style="height:34px"></div></div>""")


def _milestones(s: dict) -> str:
    tone = {"Completed": ("#E1F5EC", "#1E9A6B", "#1E8E62", "✓ "), "Upcoming": ("#EEEAFE", "#6D4FF3", "#6D4FF3", "● "),
            "Scheduled": ("#EEEFF5", "#9A9DB5", "#8B8EA8", "○ "), "Delayed": ("#FDE8E8", "#E5484D", "#B42318", "! ")}
    out = ""
    for m in s["milestones"]:
        bg, ic, tc, mk = tone[m["status"]]
        out += f"""<div class="nx-card" style="padding:22px 24px 18px">
          <div style="display:flex;gap:16px;align-items:center"><div style="width:42px;height:42px;border-radius:12px;background:{bg};color:{ic};display:flex;align-items:center;justify-content:center">{icon("diamond", 20)}</div>
          <div><div style="font-weight:600;font-size:15px">{esc(m["name"])}</div><div style="color:#8B8EA8;font-size:12px;margin-top:5px">{m["label"]}</div></div></div>
          <div style="display:flex;justify-content:space-between;margin-top:26px;font-size:12px"><span style="color:{tc};font-weight:500">{mk}{m["status"]}</span><span style="color:#9A9DB5">{m["code"]}</span></div></div>"""
    return H(f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px">{out}</div>')


_HEALTH_STYLE = {"completed": "#1E8E62", "on_track": "#1E8E62", "ahead": "#1E8E62", "not_started": "#8B8EA8",
                 "behind": "#B42318", "empty": "#8B8EA8"}


def _planned_vs_actual(s: dict) -> str:
    def bar(label, value, color):
        return (f'<div style="margin-top:16px"><div style="display:flex;justify-content:space-between;font-size:12.5px"><span style="font-weight:600">{label}</span>'
                f'<span style="color:#3B3F66">{value}%</span></div><div style="height:9px;background:#EEEEF6;border-radius:6px;margin-top:7px;overflow:hidden">'
                f'<i style="display:block;height:100%;width:{value}%;background:{color};border-radius:6px"></i></div></div>')
    gap = s["actual_pct"] - s["planned_pct"]
    txt = progress.HEALTH_TEXT[s["health"]]
    detail = "" if s["health"] in ("completed", "not_started", "empty") else f" ({gap:+d} pts vs plan)"
    c = s["counts"]
    chips = "".join(
        f'<span style="background:{bg};color:{fg};font-size:12px;font-weight:600;padding:8px 14px;border-radius:9px">{n} {label}</span>'
        for label, n, bg, fg in (("completed", c["completed"], "#E1F5EC", "#1E8E62"), ("ongoing", c["ongoing"], "#ECE8FE", "#5A3CD6"),
                                 ("upcoming", c["upcoming"], "#EEEFF5", "#6F7290"), ("delayed", c["delayed"], "#FDE8E8", "#B42318")))
    return H(f"""<div class="nx-card" style="min-height:0"><div style="display:flex;justify-content:space-between;align-items:center">
      <div class="nx-h3">Planned vs actual</div><span style="color:{_HEALTH_STYLE[s["health"]]};font-size:12px;font-weight:700">{txt}{detail}</span></div>
      {bar("Planned progress (original AI schedule, as of today)", s["planned_pct"], "#B9ADF8")}
      {bar("Actual progress (from task statuses)", s["actual_pct"], "#6D4FF3")}
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:22px">{chips}</div></div>""")


def _history(s: dict) -> str:
    if not s["history"]:
        return H("""<div class="nx-card" style="min-height:0"><div class="nx-h3">Weekly progress history</div>
          <div style="color:#8B8EA8;font-size:13px;margin-top:14px">No weekly reports have been submitted yet.</div></div>""")
    rows = ""
    for h in s["history"]:
        rows += (f'<div style="display:grid;grid-template-columns:90px 1fr 1fr 110px;gap:18px;align-items:center;padding:12px 0;border-top:1px solid #EEEEF6;font-size:12.5px">'
                 f'<span style="font-weight:600">Week {h["week"]}</span>'
                 f'<div><div style="color:#8B8EA8;font-size:11px">Planned {h["planned_pct"]}%</div><div style="height:6px;background:#EEEEF6;border-radius:5px;margin-top:5px"><i style="display:block;height:100%;width:{h["planned_pct"]}%;background:#B9ADF8;border-radius:5px"></i></div></div>'
                 f'<div><div style="color:#8B8EA8;font-size:11px">Actual {h["actual_pct"]}%</div><div style="height:6px;background:#EEEEF6;border-radius:5px;margin-top:5px"><i style="display:block;height:100%;width:{h["actual_pct"]}%;background:#6D4FF3;border-radius:5px"></i></div></div>'
                 f'<span style="color:#8B8EA8;font-size:11px">{esc(h["submitted_at"])}{" · rev " + str(h["revision"]) if h["revision"] > 1 else ""}</span></div>')
    return H(f'<div class="nx-card" style="min-height:0"><div class="nx-h3" style="margin-bottom:8px">Weekly progress history</div>{rows}</div>')


def render() -> None:
    topbar("timeline")
    project = session.project_switcher("timeline")
    if project is None:
        no_project_state()
        return
    loaded = portfolio.load(session.user_id(), project["id"])
    plan, s = loaded["plan"], loaded["analysis"]

    head, cta = st.columns([4, 1.1], vertical_alignment="center")
    with head:
        html(f"""<div class="nx-eyebrow">{esc(project["title"].upper())} / PROJECT DELIVERY</div>
        <div class="nx-h1">A clear path to launch.</div>
        <p class="nx-sub" style="font-size:14px">{s["range_text"]} · {s["weeks"]}-week delivery plan</p>""")
    with cta:
        st.button("Report weekly progress", key="tl_nx_progress", type="primary", on_click=go, args=("progress",))
        st.button("View project plan", key="tl_nx_lt_plan", on_click=go, args=("plan",))

    spacer(14)
    a, b, c = st.columns(3, gap="medium")
    status_color = _HEALTH_STYLE[s["health"]]
    with a:
        html(f"""<div class="nx-stat" style="min-height:100px;padding:18px 22px"><div class="l" style="font-size:12px">Overall progress (actual)</div>
        <div style="display:flex;justify-content:space-between;align-items:baseline;margin:6px 0 8px"><span style="font-size:30px;font-weight:700">{s["pct"]}%</span>
        <span style="color:#8B8EA8;font-size:11px;margin-right:20px">{s["done_tasks"]} of {s["total_tasks"]} tasks · plan {s["planned_pct"]}%</span></div>
        <div style="position:relative;height:5px;background:#EEEEF6;border-radius:5px;overflow:visible"><i style="display:block;height:100%;width:{s["pct"]}%;background:#6D4FF3;border-radius:5px"></i>
        <i title="Planned" style="position:absolute;top:-3px;left:{s["planned_pct"]}%;width:2px;height:11px;background:#B9ADF8"></i></div></div>""")
    with b:
        html(f"""<div class="nx-stat" style="min-height:100px;padding:18px 22px"><div class="l" style="font-size:12px">Next milestone</div>
        <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:12px"><span style="font-size:30px;font-weight:700">{s["next_label"]}</span>
        <span style="color:#8B8EA8;font-size:11px;margin-right:20px">{esc(s["next_desc"])}</span></div></div>""")
    with c:
        html(f"""<div class="nx-stat" style="min-height:100px;padding:18px 22px"><div class="l" style="font-size:12px">Target launch</div>
        <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:12px"><span style="font-size:30px;font-weight:700">{s["launch_label"]}</span>
        <span style="color:{status_color};font-size:11px;margin-right:20px;font-weight:600">{progress.HEALTH_TEXT[s["health"]]}</span></div></div>""")

    spacer(8)
    html(_gantt(s))
    html(f"""<div style="display:flex;justify-content:space-between;align-items:baseline;margin:34px 0 14px">
      <span style="font-size:21px;font-weight:700">Milestones</span><span style="color:#9A9DB5;font-size:12px">{s["snapshot_text"]}</span></div>""")
    html(_milestones(s))
    spacer(14)
    left, right = st.columns(2, gap="medium")
    with left:
        html(_planned_vs_actual(s))
    with right:
        html(_history(s))
    html('<div style="color:#8B8EA8;font-size:12px;margin-top:14px">The planned schedule always shows the original AI plan. Actual progress is calculated from saved task statuses and never changes the plan.</div>')
