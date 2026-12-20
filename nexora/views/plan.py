"""Project plan screen (unified roadmap)."""
from __future__ import annotations

import streamlit as st

from .. import data, session, store
from ..components import H, esc, go, html, no_project_state, spacer, topbar, icon

_MOD_TONES = ["#6D4FF3", "#6D4FF3", "#1B9FC9", "#1B9FC9", "#6D4FF3", "#1B9FC9"]


def _week_label(m: dict) -> str:
    a, b = m["start_week"], m["end_week"]
    return f"Week {a}" if a == b else f"Weeks {a}–{b}"


def _empty(text: str) -> str:
    return f'<div style="color:#8B8EA8;font-size:12.5px;margin-top:16px">{text}</div>'


def _architecture(plan: dict) -> str:
    boxes = plan.get("architecture") or []
    if not boxes:
        return H(_empty("The Architect did not describe any components."))
    top, bottom = boxes[:3], boxes[3:6]
    def box(b, tone):
        bg = "#EEEAFE" if tone == "top" else "#F4F5FA"
        return (f'<div style="background:{bg};border-radius:12px;padding:16px 16px 14px;min-height:62px">'
                f'<div style="font-size:13px;font-weight:600">{esc(b["name"])}</div>'
                f'<div style="font-size:11px;color:#8B8EA8;margin-top:5px">{esc(b["detail"])}</div></div>')
    cols = ""
    for i in range(3):
        if i >= len(top):
            cols += "<div></div>"
        else:
            cols += (f'<div>{box(top[i], "top")}<div style="width:1px;height:14px;background:#D9DAE8;margin:0 auto"></div>'
                     f'{box(bottom[i], "bottom") if i < len(bottom) else ""}</div>')
        if i < 2:
            cols += '<div style="color:#8B6DF5;font-size:18px;align-self:start;margin-top:20px;text-align:center">→</div>'
    return H(f'<div style="display:grid;grid-template-columns:1fr 26px 1fr 26px 1fr;gap:6px;margin-top:22px">{cols}</div>')


def _schema(plan: dict) -> str:
    if not plan.get("schema"):
        return H(_empty("No database entities were described."))
    rows = "".join(
        f'<div style="display:grid;grid-template-columns:118px 1fr;padding:13px 0;{"border-top:1px solid #EEEEF6;" if i else ""}font-size:11.5px">'
        f'<span style="color:#6D4FF3;font-weight:600;font-size:12.5px">{esc(e["entity"])}</span><span style="color:#8B8EA8">{esc(e["fields"])}</span></div>'
        for i, e in enumerate(plan["schema"]))
    return H(f'<div style="margin-top:16px">{rows}</div>')


def _modules(plan: dict) -> str:
    cards = ""
    for i, m in enumerate(plan["modules"]):
        tone = _MOD_TONES[i % len(_MOD_TONES)]
        s = m["summary"]
        cards += f"""<div class="nx-card" style="padding:22px 22px 18px;display:flex;flex-direction:column;gap:14px;min-height:140px">
          <div style="display:flex;gap:14px;align-items:baseline"><span style="color:{tone};font-weight:600;font-size:13px">{i + 1:02d}</span>
          <span style="font-weight:600;font-size:15px">{esc(m["name"])}</span></div>
          <div style="color:#8B8EA8;font-size:12px;line-height:1.55">{esc(s[0])}<br>{esc(s[1]) if len(s) > 1 else ""}</div>
          <div style="display:flex;justify-content:space-between;margin-top:auto;font-size:12px">
          <span style="color:{tone};font-weight:500">{_week_label(m)}</span>
          <span style="color:#8B8EA8">{m.get("tasks", 4)} tasks ↗</span></div></div>"""
    return H(f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px">{cards}</div>')


# --- sections that only exist for a generated (non-demo) plan --------------

def _card(title: str, body: str, badge: str = "") -> str:
    badge_html = (f'<span style="color:#6D4FF3;font-size:10px;font-weight:700;letter-spacing:.07em">{esc(badge)}</span>'
                  if badge else "")
    return (f'<div class="nx-card" style="min-height:0"><div style="display:flex;justify-content:space-between;align-items:center">'
            f'<div class="nx-h3">{esc(title)}</div>{badge_html}</div>{body}</div>')


def _bullets(items: list, empty: str) -> str:
    if not items:
        return _empty(empty)
    lis = "".join(f'<li style="margin:0 0 8px">{esc(i)}</li>' for i in items)
    return f'<ul style="margin:16px 0 0;padding-left:18px;font-size:13px;color:#3B3F66;line-height:1.5">{lis}</ul>'


def _requirements(plan: dict) -> str:
    req = plan.get("requirements") or {}
    fn, nf = req.get("functional", []), req.get("non_functional", [])
    left = _card("Functional requirements", _bullets(fn, "Not provided by the Architect."), f"{len(fn)} ITEMS")
    right = _card("Non-functional requirements", _bullets(nf, "Not provided by the Architect."), f"{len(nf)} ITEMS")
    return H(f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">{left}{right}</div>')


def _week_html(w: dict) -> str:
    rows = ""
    for t in w["tasks"]:
        tag = ('<span style="background:#FDF1DD;color:#B7791F;font-size:10px;font-weight:600;padding:2px 7px;'
               'border-radius:6px;margin-left:8px" title="Not written by the model">template</span>'
               if t["source"] == "fallback" else "")
        rows += (f'<div style="display:grid;grid-template-columns:1fr 210px;gap:16px;padding:11px 0;border-top:1px solid #EEEEF6;font-size:13px">'
                 f'<span>{esc(t["text"])}{tag}</span>'
                 f'<span style="color:#6D4FF3;font-weight:600">Member {t["member"]} <span style="color:#8B8EA8;font-weight:400">· {esc(t["role"])}</span></span></div>')
    out_tag = " (derived)" if w["outcome_source"] == "fallback" else ""
    return H(f'<div style="padding:2px 4px">{rows}<div style="border-top:1px solid #EEEEF6;padding-top:12px;font-size:12.5px;color:#1E8E62">'
             f'<b>Expected outcome{out_tag}:</b> {esc(w["outcome"])}</div></div>')


def _team_cards(plan: dict) -> str:
    cards = ""
    for m in plan["team"]:
        items = "".join(
            f'<div style="padding:7px 0;border-top:1px solid #EEEEF6;font-size:12px;color:#3B3F66">'
            f'<span style="color:#6D4FF3;font-weight:600;margin-right:8px">W{t["week"]}</span>{esc(t["text"])}</div>'
            for t in m["tasks"])
        weeks = sorted({t["week"] for t in m["tasks"]})
        span = f"Weeks {weeks[0]}–{weeks[-1]}" if weeks else "—"
        cards += (f'<div class="nx-card" style="padding:20px 20px 12px;min-height:0">'
                  f'<div style="display:flex;justify-content:space-between;align-items:baseline"><span style="font-weight:700;font-size:15px">Member {m["member"]}</span>'
                  f'<span style="color:#6D4FF3;font-size:12px;font-weight:600">{m["task_count"]} tasks</span></div>'
                  f'<div style="color:#8B8EA8;font-size:12px;margin:4px 0 12px">{esc(m["role"])} · {span}</div>'
                  f'<div style="max-height:240px;overflow-y:auto">{items}</div></div>')
    return H(f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px">{cards}</div>')


def _risks(plan: dict) -> str:
    body = "".join(
        f'<div style="padding:12px 0;border-top:1px solid #EEEEF6;font-size:13px"><div style="font-weight:600">{esc(r["risk"])}</div>'
        f'<div style="color:#8B8EA8;margin-top:4px">Mitigation: {esc(r["solution"])}</div></div>'
        for r in plan.get("risks", []))
    return H(_card("Risks & mitigation", f'<div style="margin-top:10px">{body}</div>' if body else _empty("No risks were produced."),
                   f'{len(plan.get("risks", []))} RISKS'))


def _validation_card(plan: dict) -> str:
    v = plan.get("validation") or {}
    issues, notes, repairs = v.get("issues", []), v.get("notes", []), v.get("repairs", [])
    total, fb = v.get("total_tasks", 0), v.get("fallback_tasks", 0)
    if issues:
        status = '<span style="background:#FDF1DD;color:#B7791F;font-size:11px;font-weight:700;padding:7px 14px;border-radius:8px">NEEDS REVIEW</span>'
    else:
        status = '<span style="background:#E1F5EC;color:#1E8E62;font-size:11px;font-weight:700;padding:7px 14px;border-radius:8px">PASSED VALIDATION</span>'
    stats = (f'<div style="color:#3B3F66;font-size:13px;margin-top:16px">{total - fb} of {total} task descriptions written by the model · '
             f'{fb} derived from the Architect&#39;s design (marked <i>template</i> in the weekly view)</div>') if total else ""
    parts = stats
    if issues:
        parts += '<div style="font-weight:600;font-size:13px;margin-top:16px">Validation warnings</div>' + _bullets(issues, "")
    for n in notes:
        parts += f'<div style="color:#B7791F;font-size:12.5px;margin-top:12px">{esc(n)}</div>'
    if repairs:
        parts += (f'<div style="font-weight:600;font-size:13px;margin-top:16px">Fallbacks used ({len(repairs)})</div>'
                  + _bullets(repairs, ""))
    elif total:
        parts += '<div style="color:#1E8E62;font-size:12.5px;margin-top:12px">No fallbacks were needed.</div>'
    return H(f'<div class="nx-card" style="min-height:0"><div style="display:flex;justify-content:space-between;align-items:center">'
             f'<div class="nx-h3">Validation &amp; fallback report</div>{status}</div>{parts}</div>')


def _generated_sections(plan: dict) -> None:
    from services.blueprint import plan_to_markdown

    spacer(8)
    html('<div style="font-size:20px;font-weight:700;margin:6px 0 12px">Requirements</div>')
    html(_requirements(plan))

    spacer(8)
    html(f'<div style="display:flex;justify-content:space-between;align-items:baseline;margin:6px 0 12px">'
         f'<span style="font-size:20px;font-weight:700">Weekly timeline</span>'
         f'<span style="color:#8B8EA8;font-size:12px">{plan["weeks"]} weeks · {plan["team_size"]} members</span></div>')
    for w in plan["weekly"]:
        members = ", ".join(f"M{m}" for m in w["members"])
        with st.expander(f'Week {w["week"]} · {w["phase"]} · {len(w["tasks"])} tasks · {members}',
                         expanded=(w["week"] == 1)):
            html(_week_html(w))

    spacer(8)
    html('<div style="font-size:20px;font-weight:700;margin:6px 0 12px">Task allocation by member</div>')
    html(_team_cards(plan))

    spacer(8)
    deps = _card("Task dependencies", _bullets(plan.get("dependencies", []), "None recorded."))
    dels = _card("Expected deliverables", _bullets(plan.get("deliverables", []), "None recorded."))
    html(f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">{deps}{dels}</div>')

    spacer(8)
    html(_risks(plan))
    spacer(8)
    html(_validation_card(plan))
    spacer(8)
    st.download_button("Download project blueprint (.md)", data=plan_to_markdown(plan),
                       file_name="nexora_project_blueprint.md", mime="text/markdown", key="plan_dl_md")


def render() -> None:
    topbar("plan")
    project = session.project_switcher("plan")
    if project is None:
        no_project_state()
        return
    plan = store.get_plan(session.user_id(), project["id"])  # the ORIGINAL plan, never modified

    head, cta = st.columns([4, 1.1], vertical_alignment="center")
    with head:
        html(f"""<div class="nx-eyebrow">YOUR UNIFIED ROADMAP</div><div class="nx-h1">{esc(project["title"])}</div>
        <p class="nx-sub" style="font-size:14px">Original AI-generated plan (Software Architect + Project Manager) · saved {esc(project["created_at"][:10])}</p>""")
    with cta:
        st.button("Open timeline", key="plan_nx_rt_tl", type="primary", on_click=go, args=("timeline",))
        st.button("Weekly progress", key="plan_nx_progress", on_click=go, args=("progress",))

    n_tasks = sum(m.get("tasks", 4) for m in plan["modules"])
    spacer(10)
    objs = "".join(f'<span>{esc(o)}</span>' + ('<span style="color:#6B6F99">/</span>' if i < len(plan["objectives"]) - 1 else "")
                   for i, o in enumerate(plan["objectives"]))
    html(f"""<div style="background:#171A3C;border-radius:20px;padding:32px 36px;display:flex;justify-content:space-between;align-items:flex-start">
      <div><div style="color:#fff;font-size:26px;font-weight:700;letter-spacing:-.01em">{esc(plan["tagline"])}</div>
      <div style="color:#A7A9C4;font-size:14px;margin:16px 0 30px">{esc(plan["summary"])}</div>
      <div style="display:flex;gap:20px;align-items:center;font-size:12px;color:#C9CBE0"><span style="color:#8B6DFF;font-size:10px;font-weight:700;letter-spacing:.08em">OBJECTIVES</span>{objs}</div></div>
      <div style="display:flex;gap:48px;color:#fff;text-align:left;padding-top:6px">
        <div><div style="font-size:26px;font-weight:700">{len(plan["modules"])}</div><div style="color:#9A9DBD;font-size:12px;margin-top:4px">Modules</div></div>
        <div><div style="font-size:26px;font-weight:700">{n_tasks}</div><div style="color:#9A9DBD;font-size:12px;margin-top:4px">Tasks</div></div>
        <div><div style="font-size:26px;font-weight:700">{plan["weeks"]} weeks</div><div style="color:#9A9DBD;font-size:12px;margin-top:4px">Delivery</div></div></div></div>""")

    spacer(2)
    stack = "".join(f'<div><div style="font-size:14px;font-weight:600">{esc(t["name"])}</div><div style="color:#8B8EA8;font-size:11px;margin-top:5px">{esc(t["role"])}</div></div>'
                    for t in plan["tech_stack"]) or '<div style="color:#8B8EA8;font-size:12.5px">The Architect did not specify a technology stack.</div>'
    html(f"""<div class="nx-card" style="padding:22px 26px;display:grid;grid-template-columns:130px repeat({max(len(plan["tech_stack"]), 1)},1fr);align-items:center">
      <span style="color:#9A9DB5;font-size:11px;font-weight:600;letter-spacing:.07em">TECH STACK</span>{stack}</div>""")

    spacer(2)
    a, b = st.columns([1.35, 1], gap="medium")
    with a:
        html(f"""<div class="nx-card" style="min-height:0"><div style="display:flex;justify-content:space-between;align-items:center">
          <div class="nx-h3">System architecture</div><span style="color:#6D4FF3;font-size:10px;font-weight:700;letter-spacing:.07em;margin-right:20px">{esc((plan.get("architecture_style") or "").upper())}</span></div>{_architecture(plan)}</div>""")
    with b:
        html(f"""<div class="nx-card" style="min-height:0"><div style="display:flex;justify-content:space-between;align-items:center">
          <div class="nx-h3">Database schema</div><span style="color:#6D4FF3;font-size:10px;font-weight:700;letter-spacing:.07em;margin-right:20px">{len(plan["schema"])} ENTITIES</span></div>{_schema(plan)}</div>""")

    spacer(8)
    html(f"""<div style="display:flex;justify-content:space-between;align-items:baseline;margin:6px 0 12px">
      <span style="font-size:20px;font-weight:700">Modules &amp; implementation tasks</span>
      <span style="color:#8B8EA8;font-size:12px">{n_tasks} tasks · {n_tasks // max(1, len(plan["modules"]))} per module</span></div>""")
    html(_modules(plan))
    html('<div style="color:#1E8E62;font-size:12px;margin-top:14px">✓ Both agent outputs are synchronized into this roadmap.</div>')
    if plan.get("weekly"):
        _generated_sections(plan)
