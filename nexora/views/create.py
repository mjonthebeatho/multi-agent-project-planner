"""Create-project screen (step 1: project brief)."""
from __future__ import annotations

import streamlit as st

from .. import backend, data
from ..components import H, go, html, icon, page_header, spacer, topbar

_STEPS = [("1", "Project brief", True), ("2", "AI collaboration", False), ("3", "Your roadmap", False)]


def _stepper() -> str:
    out = ""
    for i, (n, label, on) in enumerate(_STEPS):
        circ = ("background:#4B2FC9;color:#fff" if on else "background:#E5E0FC;color:#7B5CF0")
        col = "#4B2FC9" if on else "#7B5CF0"
        out += (f'<div style="display:flex;align-items:center;gap:14px"><span style="{circ};width:32px;height:32px;'
                f'border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:600;font-size:13px">{n}</span>'
                f'<span style="color:{col};font-size:14px;font-weight:{600 if on else 500}">{label}</span></div>')
        if i < 2:
            out += '<span style="color:#9A86F0;font-size:18px">→</span>'
    return H(f'<div style="background:#EEEBFD;border-radius:16px;padding:22px 24px;display:flex;justify-content:space-between;align-items:center">{out}</div>')


def _start(brief: dict) -> None:
    ss = st.session_state
    if not brief["title"].strip() or not brief["description"].strip():
        ss.form_error = "Add a project title and a short description so your AI team has something to work with."
        return
    try:
        backend.normalize_brief(brief)
    except backend.PipelineError as exc:
        ss.form_error = str(exc)
        return
    ss.form_error = ""
    ss.pending_run = brief
    ss.page = "ai"


def render() -> None:
    ss = st.session_state
    ss.setdefault("f_title", "")
    ss.setdefault("f_desc", "")
    ss.setdefault("f_type", data.PROJECT_TYPES[0])
    ss.setdefault("f_team", 4)
    ss.setdefault("f_weeks", 6)
    ss.setdefault("f_skill", "Intermediate")
    ss.setdefault("form_error", "")

    topbar("create")
    page_header("IDEA → INTELLIGENCE → EXECUTION", "What are you building?",
                "Give your AI team the context. They’ll take care of the complexity.")
    spacer(8)
    html(_stepper())
    spacer(4)

    main, side = st.columns([2.1, 1], gap="medium")
    with main:
        with st.container(key="card_form"):
            html('<div class="nx-h3" style="margin:0;font-size:19px;font-weight:700">Project details</div>'
                 '<p class="nx-sub" style="font-size:14px;margin:8px 0 22px">Be specific. A thoughtful brief creates a stronger plan.</p>'
                 '<div style="display:flex;justify-content:space-between;font-size:14px;font-weight:600;margin-bottom:10px">'
                 '<span>Project title</span><span style="color:#9A9DB5;font-size:12px;font-weight:400">Required</span></div>')
            st.text_input("Project title", key="f_title", label_visibility="collapsed", placeholder="e.g. Campus event planner")
            html('<div style="font-size:14px;font-weight:600;margin:14px 0 10px">Describe your idea</div>')
            st.text_area("Describe your idea", key="f_desc", height=190, label_visibility="collapsed",
                         placeholder="What should it do, who is it for, and what must the first version include?")
            html('<div style="color:#8B8EA8;font-size:12px;margin:-4px 0 12px">Include your audience, core features, and delivery goals.</div>'
                 '<div style="font-size:14px;font-weight:600;margin:10px 0 10px">Project type</div>')
            st.pills("Project type", data.PROJECT_TYPES, key="f_type", selection_mode="single",
                     label_visibility="collapsed")
            html('<div style="font-size:14px;font-weight:600;margin:22px 0 10px">Team &amp; schedule</div>')
            t1, t2, t3 = st.columns(3)
            with t1:
                st.number_input("Team size", min_value=1, max_value=20, step=1, key="f_team")
            with t2:
                st.number_input("Duration (weeks)", min_value=1, max_value=52, step=1, key="f_weeks")
            with t3:
                st.selectbox("Team experience", backend.SKILL_LEVELS, key="f_skill")
            html('<div style="color:#8B8EA8;font-size:12px;margin-top:26px">Your idea stays private. Only your AI team has access.</div>')
        if ss.form_error:
            st.error(ss.form_error)
        spacer(2)
        foot, btn = st.columns([1.55, 1], vertical_alignment="center")
        with foot:
            html('<div style="color:#8B8EA8;font-size:13px">Your project is saved to your account when the plan is ready.</div>')
        with btn:
            brief = {"title": ss.f_title, "description": ss.f_desc, "project_type": ss.get("f_type") or "Web application",
                     "team_size": ss.f_team, "duration_weeks": ss.f_weeks, "skill_level": ss.f_skill}
            st.button("Generate Project Plan", key="gen_nx_rt", type="primary", on_click=_start, args=(brief,))

    with side:
        html("""
        <div style="background:#171A3C;border-radius:20px;padding:34px 30px 34px">
          <div style="color:#8B6DFF">""" + icon("spark", 22) + """</div>
          <div style="color:#fff;font-size:22px;font-weight:700;margin:28px 0 12px;letter-spacing:-.01em">A great plan starts here.</div>
          <div style="color:#A7A9C4;font-size:14px;line-height:1.45;margin-bottom:26px">Think of this as a conversation<br>with your future technical team.</div>
          <div style="display:flex;flex-direction:column;gap:20px">
            <div style="display:flex;gap:16px"><span style="color:#8B6DFF;font-size:12px;font-weight:600;padding-top:2px">01</span><div><div style="color:#fff;font-size:14px;font-weight:600">Who is it for?</div><div style="color:#8E91B0;font-size:12px;margin-top:4px">Define your users and their problem.</div></div></div>
            <div style="display:flex;gap:16px"><span style="color:#8B6DFF;font-size:12px;font-weight:600;padding-top:2px">02</span><div><div style="color:#fff;font-size:14px;font-weight:600">What does success look like?</div><div style="color:#8E91B0;font-size:12px;margin-top:4px">Describe your most important features.</div></div></div>
            <div style="display:flex;gap:16px"><span style="color:#8B6DFF;font-size:12px;font-weight:600;padding-top:2px">03</span><div><div style="color:#fff;font-size:14px;font-weight:600">What are your constraints?</div><div style="color:#8E91B0;font-size:12px;margin-top:4px">Share your timeline or preferred stack.</div></div></div>
          </div></div>""")
        spacer(2)
        html("""
        <div class="nx-card" style="padding:28px 24px">
          <div class="nx-h3" style="font-size:19px">What happens next?</div>
          <div style="display:flex;flex-direction:column;gap:26px;margin-top:26px">
            <div style="display:flex;gap:16px;align-items:center"><div style="width:42px;height:42px;border-radius:12px;background:#EEEAFE;color:#6D4FF3;font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center">01</div>
              <div><div style="font-weight:600;font-size:14px">Software Architect</div><div style="color:#8B8EA8;font-size:12px;margin-top:4px">Architecture, schema, stack &amp; modules</div></div></div>
            <div style="display:flex;gap:16px;align-items:center"><div style="width:42px;height:42px;border-radius:12px;background:#E3F4FD;color:#2AA7DC;font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center">02</div>
              <div><div style="font-weight:600;font-size:14px">Project Manager</div><div style="color:#8B8EA8;font-size:12px;margin-top:4px">Tasks, weekly schedules &amp; deadlines</div></div></div>
          </div>
          <div style="border-top:1px solid #EEEEF6;margin-top:26px;padding-top:18px;color:#7C7F9A;font-size:13px">One unified roadmap. Ready to build.</div>
        </div>""")
