"""Landing / hero screen."""
from __future__ import annotations

import math
import random

import streamlit as st

from ..components import H, go, html, icon, logo


def _network(seed: int, cx: float, cy: float, r: float, c1: str, c2: str, uid: str) -> str:
    """Glowing polygonal node-network 'sphere'."""
    rnd = random.Random(seed)
    pts = []
    for _ in range(46):
        a, d = rnd.random() * math.tau, r * 0.88 * math.sqrt(rnd.random())
        pts.append((cx + d * math.cos(a), cy + d * math.sin(a)))
    lines = []
    for i, (x, y) in enumerate(pts):
        near = sorted(range(len(pts)), key=lambda j: (pts[j][0] - x) ** 2 + (pts[j][1] - y) ** 2)[1:4]
        for j in near:
            lines.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{pts[j][0]:.1f}" y2="{pts[j][1]:.1f}"/>')

    def ring(rr: float, n: int, jit: float) -> str:
        v = []
        for k in range(n):
            a = math.tau * k / n
            d = rr * (1 + rnd.uniform(-jit, jit))
            v.append(f"{cx + d * math.cos(a):.1f},{cy + d * math.sin(a):.1f}")
        return " ".join(v)

    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.choice([1.6, 2.2, 3.2])}" fill="{c2}"/>' for x, y in pts[::2]
    )
    glow = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#fff" filter="url(#g{uid})"/>' for x, y in pts[:5]
    )
    return f"""
    <g>
      <circle cx="{cx}" cy="{cy}" r="{r * 1.5:.0f}" fill="url(#rg{uid})"/>
      <polygon points="{ring(r, 12, .05)}" fill="none" stroke="{c1}" stroke-width="3.2" filter="url(#g{uid})" opacity=".95"/>
      <polygon points="{ring(r * .9, 14, .07)}" fill="none" stroke="{c2}" stroke-width="1.3" opacity=".7"/>
      <polygon points="{ring(r * 1.14, 16, .03)}" fill="none" stroke="{c1}" stroke-width=".8" opacity=".35"/>
      <g stroke="{c2}" stroke-width=".8" opacity=".55">{"".join(lines)}</g>
      {dots}{glow}
    </g>"""


def _art() -> str:
    defs = ""
    for uid, col in (("a", "#7C5CFF"), ("b", "#36B8F5")):
        defs += (f'<radialGradient id="rg{uid}"><stop offset="0" stop-color="{col}" stop-opacity=".20"/>'
                 f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>'
                 f'<filter id="g{uid}" x="-50%" y="-50%" width="200%" height="200%">'
                 f'<feGaussianBlur stdDeviation="3.2" result="b"/><feMerge><feMergeNode in="b"/>'
                 f'<feMergeNode in="SourceGraphic"/></feMerge></filter>')
    defs += ('<linearGradient id="path" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8B6DFF"/>'
             '<stop offset="1" stop-color="#4CC3FF"/></linearGradient>')
    sparkles = "".join(
        f'<g stroke="#8A8EC4" stroke-width="1" opacity=".7"><path d="M{x-5} {y}h10M{x} {y-5}v10"/></g>'
        for x, y in ((320, 128), (500, 278), (36, 322), (432, 400), (240, 436))
    )
    stars = "".join(
        f'<circle cx="{x}" cy="{y}" r="1.4" fill="#8A8EC4" opacity=".7"/>'
        for x, y in ((224, 40), (310, 110), (350, 200), (30, 210), (160, 470), (480, 440), (150, 130))
    )
    return f"""
    <svg viewBox="0 0 560 520" width="100%" style="display:block;max-width:600px">
      <defs>{defs}</defs>
      <ellipse cx="270" cy="270" rx="270" ry="150" transform="rotate(35 270 270)" fill="none" stroke="#2C3170" stroke-width="1"/>
      <ellipse cx="270" cy="270" rx="230" ry="110" transform="rotate(-20 270 270)" fill="none" stroke="#252A63" stroke-width="1"/>
      {sparkles}{stars}
      {_network(7, 168, 168, 98, "#7C5CFF", "#B7A6FF", "a")}
      {_network(21, 392, 362, 96, "#36B8F5", "#9BE0FF", "b")}
      <path d="M232 212 C 290 190, 270 250, 292 262 S 322 300, 330 318" fill="none" stroke="url(#path)" stroke-width="7"
            stroke-linecap="round" opacity=".25" filter="url(#ga)"/>
      <path d="M232 212 C 290 190, 270 250, 292 262 S 322 300, 330 318" fill="none" stroke="url(#path)" stroke-width="3"
            stroke-linecap="round" filter="url(#ga)"/>
      <circle cx="292" cy="262" r="4.5" fill="#fff" filter="url(#ga)"/>
    </svg>"""


def render() -> None:
    # --- nav bar ---------------------------------------------------------
    c_logo, c_nav, c_sign, c_cta = st.columns([2.2, 4.4, 1.1, 1.7], vertical_alignment="center")
    with c_logo:
        html(logo(size=21))
    with c_nav:
        html("""<div style="display:flex;gap:56px;justify-content:center;color:#A9ABC8;font-size:15px">
        <span>Product</span><span>How it works</span><span>Built for builders</span></div>""")
    with c_sign:
        st.button("Sign in", key="land_sign", type="tertiary", on_click=go, args=("dashboard",))
    with c_cta:
        st.button("Get started", key="cta_nx_ur_get", type="primary", on_click=go, args=("dashboard",))

    html('<div style="height:56px"></div>')

    # --- hero ------------------------------------------------------------
    left, right = st.columns([1.05, 1], vertical_alignment="center")
    with left:
        html(f"""
        <div style="display:inline-flex;align-items:center;gap:8px;background:#1C1B3E;color:#B8A8FF;border-radius:999px;
             padding:10px 18px;font-size:11px;font-weight:600;letter-spacing:.06em">
          <span style="color:#8B6DFF">{icon("spark", 12)}</span>THE NEXT CHAPTER OF BUILDING</div>
        <div class="nx-hero">Turn Your Ideas<br>Into Executable<br>Projects.</div>
        <div style="color:#B7A2F5;font-size:24px;font-weight:500;margin:34px 0 18px">From Idea to Execution.</div>
        <p style="color:#A7A9C4;font-size:17px;line-height:1.42;max-width:480px;margin:0 0 34px">
          One idea. Two specialized AI agents. A complete blueprint for what to build, how to build it, and when to ship.</p>
        """)
        b1, b2, _ = st.columns([1.2, 1.35, 1.2])
        with b1:
            st.button("Start Planning", key="hero_nx_ur_start", type="primary", on_click=go, args=("create",))
        with b2:
            st.button("Explore workspace", key="hero_nx_ur_explore", on_click=go, args=("dashboard",))
    with right:
        html(f"""
        <div style="position:relative;max-width:620px;margin-left:auto">
          {_art()}
          <div class="nx-float" style="left:0;top:2%">
            <small><b>01</b> &nbsp;/&nbsp; SOFTWARE ARCHITECT</small>Designed for possibility.</div>
          <div class="nx-float b" style="right:-4%;bottom:2%">
            <small><b>02</b> &nbsp;/&nbsp; PROJECT MANAGER</small>Engineered for execution.</div>
        </div>""")

    st.markdown("""<style>
    .nx-hero{font-size:68px;line-height:1.06;font-weight:700;color:#fff !important;letter-spacing:-.025em;margin:34px 0 0;}
    .nx-float{position:absolute;background:#1D2040;border:1px solid #2A2E58;border-radius:12px;padding:16px 20px;
      color:#fff;font-size:14px;font-weight:500;min-width:200px;box-shadow:0 12px 36px rgba(0,0,0,.35)}
    .nx-float small{display:block;font-size:10px;letter-spacing:.06em;color:#A99BFF;margin-bottom:8px;font-weight:500}
    .nx-float small b{font-weight:600}
    .nx-float.b small{color:#6CCBFF}
    [class*="hero_nx_ur_explore"] [data-testid="stBaseButton-secondary"]{background:#1D2040 !important;border:1px solid #2A2E58 !important;color:#fff !important}
    [class*="land_sign"] button, [class*="land_sign"] button p{color:#fff !important;font-weight:500}
    [class*="land_sign"] button:hover{background:rgba(255,255,255,.06) !important}
    </style><i class="nx-hide"></i>""", unsafe_allow_html=True)
