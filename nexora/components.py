"""Shared HTML helpers, icons, sidebar and top bar."""
from __future__ import annotations

import streamlit as st

PAGES = [
    ("dashboard", "Dashboard", ":material/grid_view:"),
    ("create", "Create project", ":material/add:"),
    ("ai", "AI workspace", ":material/smart_toy:"),
    ("projects", "My projects", ":material/folder:"),
    ("plan", "Project plan", ":material/description:"),
    ("timeline", "Timeline", ":material/view_timeline:"),
    ("progress", "Weekly progress", ":material/fact_check:"),
]
# Account pages live in the sidebar footer, not in the main navigation.
ACCOUNT_PAGES = [
    ("profile", "Profile", ":material/person:"),
    ("settings", "Settings", ":material/settings:"),
    ("help", "Help & documentation", ":material/help:"),
]
CRUMBS = {p[0]: p[1] for p in PAGES + ACCOUNT_PAGES}


def H(s: str) -> str:
    """Collapse a multi-line HTML snippet so Markdown never treats it as code."""
    return "".join(line.strip() for line in s.strip().splitlines())


def esc(text) -> str:
    """HTML-escape model / user text before it goes into an unsafe_allow_html snippet."""
    from html import escape
    return escape(str(text), quote=True).replace("$", "&#36;")


def html(s: str, target=None) -> None:
    (target or st).markdown(H(s), unsafe_allow_html=True)


def field_label(text: str) -> None:
    """Visible label above an input (the theme hides Streamlit's own labels)."""
    html(f'<div class="nx-label">{esc(text)}</div>')


def spacer(px: int = 16) -> None:
    html(f'<div style="height:{px}px"></div>')


_ICONS = {
    "spark": '<path d="M12 3c.7 4.6 2.4 6.3 7 7-4.6.7-6.3 2.4-7 7-.7-4.6-2.4-6.3-7-7 4.6-.7 6.3-2.4 7-7z"/>',
    "arrow_ur": '<path d="M7 17 17 7M8 7h9v9"/>',
    "list": '<path d="M5 7h14M5 12h14M5 17h9"/>',
    "cmd": '<path d="M9 9h6v6H9zM9 9V7a2 2 0 1 0-2 2h2zM15 9h2a2 2 0 1 0-2-2v2zM9 15H7a2 2 0 1 0 2 2v-2zM15 15v2a2 2 0 1 0 2-2h-2z"/>',
    "diamond": '<path d="M12 3l9 9-9 9-9-9z"/><path d="M12 8l4 4-4 4-4-4z"/>',
    "wave": '<path d="M3 12c2.5-6 4.5-6 6 0s3.5 6 6 0 3-6 6 0"/>',
    "bolt": '<path d="M4 12h4l2-5 4 10 2-5h4"/>',
    "chev": '<path d="m9 6 6 6-6 6"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
}


def icon(name: str, size: int = 18, color: str = "currentColor", sw: float = 1.8) -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{_ICONS[name]}</svg>'
    )


def go(page: str) -> None:
    """on_click callback: switch the visible page."""
    st.session_state.page = page


def logo(dark: bool = True, size: int = 19) -> str:
    return H(f"""
    <div class="nx-logo"><div class="nx-logo-mark">{icon("spark", 20, "#fff", 1.7)}</div>
    <div><div class="nx-logo-name" style="font-size:{size}px;{'' if dark else 'color:#171A3C'}">NEXORA</div>
    <div class="nx-logo-sub">AI WORKSPACE</div></div></div>""")


def sidebar(active: str, ws_name: str, ws_sub: str, stats: dict | None = None) -> None:
    """Sidebar. ``stats`` = {"total", "done_tasks", "total_tasks", "overall_pct"} of the logged-in user."""
    from . import session
    stats = stats or {"total": 0, "done_tasks": 0, "total_tasks": 0, "overall_pct": 0}
    with st.sidebar:
        html(logo())
        html(f"""<div class="nx-ws"><div><b>{esc(ws_name)}</b><span>{esc(ws_sub)}</span></div>
        <span style="color:#8F93B3">{icon("chev", 16)}</span></div>""")
        html('<div class="nx-side-label">WORKSPACE</div>')
        for key, label, mat in PAGES:
            st.button(label, key=f"nav_{key}", icon=mat, on_click=go, args=(key,),
                      type="primary" if key == active else "secondary")
        html('<div style="height:max(16px, calc(100vh - 960px))"></div>')
        if stats["total"]:
            detail = f'{stats["done_tasks"]} of {stats["total_tasks"]} tasks complete'
            title, pct_ = "Your overall progress", stats["overall_pct"]
        else:
            detail, title, pct_ = "Create a project to get started", "No projects yet", 0
        html(f"""<div class="nx-usage"><b>{title}</b>
        <small>{detail}</small>
        <div class="bar"><i style="width:{pct_}%"></i></div><small>{pct_}% complete</small></div>""")

        with st.container(key="side_account"):
            html('<div class="nx-side-label nx-acct-label">MY ACCOUNT</div>')
            name, email = session.user_name() or "Account", session.user_email()
            html(f"""<div class="nx-acct"><b>{esc(name)}</b>
            {f'<span>{esc(email)}</span>' if email else ''}</div>""")
            for key, label, mat in ACCOUNT_PAGES:
                st.button(label, key=f"nav_{key}", icon=mat, on_click=go, args=(key,),
                          type="primary" if key == active else "secondary")
            st.button("Log out", key="nav_logout", icon=":material/logout:", on_click=session.logout)


def topbar(page: str) -> None:
    """Breadcrumb bar. The only extra marker is DEMO MODE, and only when the dev-only demo backend is on."""
    from . import backend
    demo = '<div class="nx-demo">DEMO MODE</div>' if backend.MODE == "demo" else ""
    html(f"""
    <div class="nx-topbar">
      <div class="nx-crumb">Workspace <i>/</i> <b>{CRUMBS[page]}</b></div>{demo}
    </div>""")


def page_header(eyebrow: str, title: str, sub: str) -> None:
    html(f"""<div class="nx-eyebrow">{eyebrow}</div><div class="nx-h1">{title}</div><p class="nx-sub">{sub}</p>""")


def stat_card(label: str, value: str, sub: str, ic: str | None = None, ok: bool = False,
              bar: int | None = None) -> str:
    ic_html = f'<div class="ic">{icon(ic, 18)}</div>' if ic else ""
    bar_html = ""
    if bar is not None:
        bar_html = (f'<div style="height:5px;background:#EEEEF6;border-radius:6px;margin-top:6px;overflow:hidden">'
                    f'<div style="width:{bar}%;height:100%;background:#6D4FF3;border-radius:6px"></div></div>')
    return H(f"""<div class="nx-stat">{ic_html}<div class="l">{label}</div>
      <div class="v">{value}</div><div class="s{' ok' if ok else ''}">{sub}</div>{bar_html}</div>""")


def no_project_state(message: str = "Create a project, or open one from My projects, to see this page.") -> None:
    """Shared empty state for pages that need an open project."""
    html(f"""<div class="nx-card" style="text-align:center;padding:56px 20px;margin-top:10px">
      <div style="width:54px;height:54px;border-radius:16px;background:#EEEAFE;color:#6D4FF3;display:inline-flex;align-items:center;justify-content:center">{icon("diamond", 26)}</div>
      <div style="font-size:17px;font-weight:600;margin-top:18px">No project selected</div>
      <div style="color:#8B8EA8;font-size:13px;margin-top:6px">{esc(message)}</div></div>""")
    c1, c2, _ = st.columns([1, 1, 3])
    c1.button("Create a project", key="empty_create", type="primary", on_click=go, args=("create",))
    c2.button("My projects", key="empty_projects", on_click=go, args=("projects",))
