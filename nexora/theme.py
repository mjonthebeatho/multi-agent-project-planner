"""Global CSS that turns Streamlit into the NEXORA look from Figma."""
import streamlit as st

PURPLE = "#6D4FF3"
INK = "#171A3C"
MUTED = "#7C7F9A"
NAVY = "#0F1129"

_BASE = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, .stApp, [class*="css"], button, input, textarea {
  font-family: 'Inter', -apple-system, 'Segoe UI', sans-serif !important;
}
#MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none !important; }
[data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapsedControl"], [data-testid="stSidebarHeader"] { display: none !important; }
[data-testid="stElementContainer"]:has(.nx-hide) { display: none !important; }
.nx-h3 { font-size:19px; font-weight:700; color:#171A3C; margin:0; line-height:1.3; }

.stApp { background: __BG__; color: #171A3C; }
.stMainBlockContainer, .block-container {
  max-width: none !important; padding: 0 40px 56px 40px !important;
}
[data-testid="stMain"] [data-testid="stVerticalBlock"] { gap: 0.9rem; }

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {
  background: #0F1330 !important; width: 240px !important; min-width: 240px !important;
  border-right: 0;
}
section[data-testid="stSidebar"] > div { width: 240px !important; }
[data-testid="stSidebarContent"] { padding: 0 !important; }
[data-testid="stSidebarUserContent"] { padding: 28px 16px 20px 16px !important; }
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 8px; }
section[data-testid="stSidebar"] .stButton { width: 100%; }
section[data-testid="stSidebar"] button {
  width: 100%; justify-content: flex-start !important; border: 1px solid transparent !important;
  background: transparent !important; color: #B9BCD6 !important; border-radius: 12px !important;
  height: 44px; padding: 0 16px !important; font-weight: 500; font-size: 15px;
  box-shadow: none !important;
}
section[data-testid="stSidebar"] button:hover { background: rgba(255,255,255,.05) !important; color: #fff !important; }
section[data-testid="stSidebar"] button p { font-size: 15px; font-weight: 500; margin: 0; }
section[data-testid="stSidebar"] button [data-testid="stIconMaterial"] { color: inherit; font-size: 22px; margin-right: 6px; }
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
  background: #2A2259 !important; color: #fff !important; border-color: rgba(124,92,255,.22) !important;
}

.nx-logo { display:flex; align-items:center; gap:12px; padding: 0 8px; }
.nx-logo-mark { width:34px; height:34px; border-radius:10px; background:linear-gradient(135deg,#7A5CFF,#5B3DE0);
  display:flex; align-items:center; justify-content:center; color:#fff; flex:none; }
.nx-logo-name { color:#fff; font-weight:800; font-size:19px; letter-spacing:.02em; line-height:1.05; }
.nx-logo-sub { color:#7F83A8; font-size:10px; letter-spacing:.04em; margin-top:2px; }
.nx-ws { margin:20px 0 26px; background:#181C40; border-radius:14px; padding:15px 16px;
  display:flex; align-items:center; justify-content:space-between; }
.nx-ws b { color:#fff; font-size:14px; font-weight:600; display:block; }
.nx-ws span { color:#8F93B3; font-size:12px; }
.nx-side-label { color:#7F83A8; font-size:11px; font-weight:600; letter-spacing:.1em; padding:0 8px 12px; }
.nx-usage { background:#181C40; border-radius:14px; padding:16px; margin-top:8px; }
.nx-usage b { color:#fff; font-size:14px; font-weight:600; display:block; }
.nx-usage small { color:#9a9dbd; font-size:12px; display:block; margin-top:3px; }
.nx-usage .bar { height:5px; background:#2B2F58; border-radius:6px; margin:12px 0 8px; overflow:hidden; }
.nx-usage .bar i { display:block; height:100%; background:#7A5CFF; border-radius:6px; }
/* account block (bottom of the sidebar) */
.st-key-side_account { border-top:1px solid #1E2248; margin-top:6px; padding-top:14px; gap:4px !important; }
.st-key-side_account [data-testid="stVerticalBlock"] { gap:4px !important; }
.nx-acct-label { padding-bottom:6px !important; }
.nx-acct { background:#181C40; border-radius:12px; padding:11px 14px; margin-bottom:6px; overflow:hidden; }
.nx-acct b { color:#fff; font-size:14px; font-weight:600; display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.nx-acct span { color:#8F93B3; font-size:12px; display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:2px; }
.st-key-side_account button { height:38px !important; }
.st-key-side_account button p { font-size:14px !important; }
section[data-testid="stSidebar"] .st-key-nav_logout button:hover { background:rgba(255,92,110,.12) !important; color:#FF8A98 !important; }
section[data-testid="stSidebar"] button:focus-visible { outline:2px solid #7A5CFF !important; outline-offset:1px; }
section[data-testid="stSidebar"] button { transition:background .15s, color .15s; }

/* ---------- topbar ---------- */
.nx-topbar { margin: 0 -40px 28px -40px; height: 64px; padding: 0 40px; background:#fff;
  border-bottom: 1px solid #ECEDF4; display:flex; align-items:center; gap:16px; }
.nx-crumb { font-size:15px; color:#8B8EA8; } .nx-crumb b { color:#171A3C; font-weight:600; margin-left:10px; }
.nx-crumb i { font-style:normal; margin-left:10px; color:#B3B5C8; }
.nx-demo { margin-left:auto; background:#ECE8FE; color:#5A3CD6; font-weight:700; font-size:11px; letter-spacing:.05em;
  padding:8px 16px; border-radius:10px; }

/* ---------- typography ---------- */
.nx-eyebrow { color:#7B5CF0; font-size:11.5px; font-weight:700; letter-spacing:.09em; text-transform:uppercase; }
.nx-h1 { font-size:34px; font-weight:700; color:#171A3C; line-height:1.15; margin:12px 0 10px; letter-spacing:-.015em; }
.nx-sub { color:#7C7F9A; font-size:15px; margin:0; }

/* ---------- cards ---------- */
.nx-card { background:#fff; border-radius:18px; padding:24px; box-shadow:0 1px 2px rgba(23,26,60,.04), 0 0 0 1px rgba(23,26,60,.025); }
.nx-card h3 { margin:0; font-size:19px; font-weight:700; color:#171A3C; }
.nx-stat { background:#fff; border-radius:18px; padding:22px 22px 20px; min-height:132px;
  box-shadow:0 1px 2px rgba(23,26,60,.04), 0 0 0 1px rgba(23,26,60,.025); position:relative; }
.nx-stat .l { color:#6F7290; font-size:14px; }
.nx-stat .v { font-size:36px; font-weight:700; color:#171A3C; margin:10px 0 6px; line-height:1; letter-spacing:-.01em; }
.nx-stat .s { color:#8B8EA8; font-size:12px; }
.nx-stat .ic { position:absolute; right:20px; top:20px; width:38px; height:38px; border-radius:11px; background:#EFEBFE;
  color:#6D4FF3; display:flex; align-items:center; justify-content:center; }
.nx-stat .s.ok { color:#1E8E62; }

/* arrows on buttons */
[class*="nx_ur"] button p, [class*="nx_rt"] button p, [class*="nx_plus"] button p, [class*="nx_lt"] button p {
  display:flex !important; justify-content:space-between; width:100%; align-items:center; gap:18px; }
[class*="nx_ur"] button p::after { content:"\\2197"; font-size:16px; }
[class*="nx_rt"] button p::after { content:"\\2192"; font-size:18px; }
[class*="nx_plus"] button p::after { content:"+"; font-size:20px; font-weight:400; }
[class*="nx_lt"] button p::before { content:"\\2190"; font-size:16px; order:-1; }
[class*="nx_lt"] button p { justify-content:flex-start !important; }

/* primary + secondary buttons (main area) */
[data-testid="stMain"] [data-testid="stBaseButton-primary"] {
  background:__PURPLE__ !important; border:0 !important; color:#fff !important; border-radius:12px !important;
  height:48px; padding:0 22px !important; font-weight:600; width:100%; box-shadow:0 6px 18px rgba(109,79,243,.28) !important;
}
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:hover { background:#5C3FE0 !important; }
[data-testid="stMain"] [data-testid="stBaseButton-primary"] p { font-size:15px; font-weight:600; margin:0; white-space:nowrap; }
[data-testid="stMain"] button p { white-space:nowrap; }
[data-testid="stMain"] [data-testid="stBaseButton-secondary"] {
  background:#fff !important; border:1px solid #E6E7F0 !important; color:#171A3C !important; border-radius:12px !important;
  height:46px; padding:0 20px !important; font-weight:600; width:100%;
}
[data-testid="stMain"] [data-testid="stBaseButton-tertiary"] { color:#6D4FF3 !important; font-weight:600; }
[data-testid="stMain"] [data-testid="stBaseButton-tertiary"]:hover { background:#F1EEFE !important; }

/* ---------- inputs ---------- */
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea {
  background:#F9F9FC !important; border:1px solid #E4E5EF !important; border-radius:12px !important;
  color:#171A3C !important; font-size:15px; }
[data-testid="stTextInput"] input { height:50px; padding:0 16px; }
[data-testid="stTextArea"] textarea { padding:16px; line-height:1.55; }
[data-testid="stTextInput"] [data-baseweb="input"], [data-testid="stTextArea"] [data-baseweb="textarea"] {
  background:transparent !important; border:0 !important; }
[data-testid="stTextArea"] textarea:focus, [data-testid="stTextInput"] input:focus {
  border-color:#8B6DF5 !important; box-shadow:0 0 0 3px rgba(109,79,243,.12) !important; }
[data-testid="stTextInput"] label, [data-testid="stTextArea"] label { display:none; }
/* password fields: the box (border + fill) belongs to the wrapper so the show/hide button sits inside it */
[data-testid="stTextInput"] [data-baseweb="input"]:has(button) {
  background:#F9F9FC !important; border:1px solid #E4E5EF !important; border-radius:12px !important; overflow:hidden; }
[data-testid="stTextInput"] [data-baseweb="input"]:has(button) input {
  border:0 !important; background:transparent !important; box-shadow:none !important; }
[data-testid="stTextInput"] [data-baseweb="input"]:has(button):focus-within {
  border-color:#8B6DF5 !important; box-shadow:0 0 0 3px rgba(109,79,243,.12) !important; }
[data-testid="stTextInput"] [data-baseweb="input"] button { background:transparent !important; border:0 !important;
  color:#6F7290 !important; box-shadow:none !important; }
.nx-label { font-size:13px; font-weight:600; color:#3E4163; margin:2px 0 6px; }
.nx-kv { display:grid; grid-template-columns:140px 1fr; gap:10px 16px; font-size:14px; margin-top:14px; }
.nx-kv span { color:#8B8EA8; } .nx-kv b { color:#171A3C; font-weight:600; word-break:break-all; }
[role="radiogroup"] button[data-variant="pills"] { border-radius:10px !important; background:#F1F2F8 !important;
  border:0 !important; color:#6F7290 !important; height:38px; padding:0 18px !important; font-size:13px; font-weight:500; box-shadow:none !important; }
[role="radiogroup"] button[data-variant="pills"][aria-checked="true"] { background:#ECE8FE !important; color:#5A3CD6 !important; font-weight:600 !important; }
[role="radiogroup"] button[data-variant="pills"][aria-checked="true"] p::before { content:"\\2713\\00a0"; }
[data-testid="stMain"] .stButton { width:100%; }

/* keyed containers used as cards */
[class*="st-key-card_"] { background:#fff; border-radius:18px; padding:28px 28px 24px;
  box-shadow:0 1px 2px rgba(23,26,60,.04), 0 0 0 1px rgba(23,26,60,.025); }
[class*="st-key-banner"] { background:#171A3C; border-radius:22px; padding:38px 40px; }
[class*="st-key-banner"] [data-testid="stBaseButton-primary"] { box-shadow:none !important; height:50px; }
"""

LANDING = """
.stApp { background:__NAVY__ !important; }
section[data-testid="stSidebar"] { display:none !important; }
.stMainBlockContainer, .block-container { padding:26px 72px 0 72px !important; }
"""

APP = ""


def inject(page: str) -> None:
    css = _BASE.replace("__BG__", "#F7F8FC").replace("__PURPLE__", PURPLE)
    if page == "landing":
        css += LANDING.replace("__NAVY__", NAVY)
    st.markdown(f'<style>{css}</style><i class="nx-hide"></i>', unsafe_allow_html=True)
