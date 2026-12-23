"""Reusable Streamlit presentation components for the customer experience."""

from datetime import datetime, timedelta
from html import escape

import streamlit as st


_STYLE = """
<style>
:root {
  color-scheme: dark;
  --page: #090a0d;
  --surface: #101216;
  --surface-raised: #14171c;
  --line: rgba(255,255,255,.085);
  --text: #f3f4f6;
  --muted: #969ca6;
  --accent: #8db4ff;
  --accent-soft: rgba(141,180,255,.12);
  --sidebar: #0b0c10;
}
html { scroll-behavior: smooth; }
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  *, *::before, *::after {
    animation-duration: .01ms !important;
    transition-duration: .01ms !important;
  }
}
[data-testid="stAppViewContainer"] {
  color:var(--text);
  background:radial-gradient(ellipse 52rem 38rem at 88% 0%,rgba(83,122,207,.14),transparent 72%),var(--page);
  font-family:Inter,Geist,'Segoe UI',sans-serif;
}
.stApp { background:transparent; color:var(--text); font-family:Inter,Geist,'Segoe UI',sans-serif; }
[data-testid="stAppScrollToBottomContainer"] {
  background:transparent;
  overflow-y:auto !important;
  overscroll-behavior-y:contain;
  touch-action:pan-y pinch-zoom;
  -webkit-overflow-scrolling:touch;
}
[data-testid="stHeader"] { background:rgba(9,10,13,.82); border-bottom:1px solid rgba(255,255,255,.04); }
[data-testid="stToolbar"],#MainMenu,footer { visibility:hidden; }
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stExpandSidebarButton"] {
  visibility:visible !important; color:#b6c4dc !important; border-radius:8px !important;
}
[data-testid="stSidebarCollapseButton"] button:hover,
[data-testid="stExpandSidebarButton"]:hover { background:rgba(141,180,255,.09) !important; }
[data-testid="stMainBlockContainer"] { max-width:1120px; padding:3.75rem clamp(1.1rem,3vw,2.4rem) 8rem; }
@media(min-width:781px) {
  [data-testid="stSidebar"] { width:232px !important; min-width:232px !important; }
}
[data-testid="stSidebar"] { background:var(--sidebar); border-right:1px solid var(--line); }
[data-testid="stSidebarContent"] { padding:1rem .85rem .75rem; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color:#9298a3; }
[data-testid="stSidebar"] [data-testid="stButton"] button {
  min-height:36px; background:rgba(255,255,255,.025); border:1px solid rgba(255,255,255,.08);
  color:#c8cbd2; font-size:11px;
}
[data-testid="stTextInput"] input {
  min-height:45px; background:#0d0f13; color:#f3f4f6;
  border:1px solid rgba(255,255,255,.11); border-radius:8px;
}
[data-testid="stTextInput"] input:focus {
  border-color:rgba(141,180,255,.55); box-shadow:0 0 0 1px rgba(141,180,255,.16);
}
[data-testid="stButton"] button,[data-testid="stFormSubmitButton"] button {
  min-height:40px; border-radius:8px; font-weight:600;
  transition:transform .16s ease,border-color .16s ease,background .16s ease,box-shadow .16s ease;
}
[data-testid="stButton"] button[data-testid="stBaseButton-secondary"] {
  border-color:rgba(255,255,255,.09); background:#14171c; color:#d5d8de;
}
[data-testid="stButton"] button[data-testid="stBaseButton-primary"],
[data-testid="stFormSubmitButton"] button[data-testid="stBaseButton-primary"] {
  border-color:#eef2f8; background:#eef2f8; color:#111318;
}
[data-testid="stButton"] button:hover,[data-testid="stFormSubmitButton"] button:hover {
  transform:translateY(-1px); border-color:rgba(141,180,255,.48);
  box-shadow:0 5px 18px rgba(60,98,170,.11);
}
@keyframes message-in { from { opacity:0; transform:translateY(4px); } to { opacity:1; transform:translateY(0); } }
@keyframes typing-bounce {
  0%,60%,100% { opacity:.38; transform:translateY(0); }
  30% { opacity:1; transform:translateY(-4px); }
}
[data-testid="stChatMessage"] {
  max-width:820px; margin:0 auto; gap:11px; padding:.78rem 0; border:0; background:transparent;
  animation:message-in .2s ease-out both;
}
[data-testid="stChatMessageContent"] {
  max-width:820px; color:#d7dae0; line-height:1.75; font-size:15px;
}
[data-testid="stChatMessageContent"] p { margin-bottom:.8rem; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
  flex-direction:row-reverse;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageAvatarUser"] {
  display:none;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {
  width:fit-content; max-width:min(75%,700px); margin-left:auto; padding:11px 15px;
  border:1px solid rgba(255,255,255,.075); border-radius:13px 5px 13px 13px;
  background:#171a20; color:#e6e8ed; line-height:1.65;
}
[data-testid="stChatMessageAvatarCustom"] {
  width:30px !important; height:30px !important; border-radius:9px !important;
  border:1px solid rgba(141,180,255,.2); object-fit:cover;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarCustom"]) [data-testid="stChatMessageContent"] {
  max-width:calc(100% - 44px); padding:2px 0 0;
}
.typing-indicator { display:flex; align-items:center; gap:4px; height:23px; padding-top:2px; }
.typing-indicator i {
  width:5px; height:5px; border-radius:50%; background:#abc3ec;
  animation:typing-bounce 1.05s ease-in-out infinite;
}
.typing-indicator i:nth-child(2) { animation-delay:.14s; }
.typing-indicator i:nth-child(3) { animation-delay:.28s; }
.sr-only {
  position:absolute; width:1px; height:1px; padding:0; margin:-1px;
  overflow:hidden; clip:rect(0,0,0,0); white-space:nowrap; border:0;
}
[data-testid="stBottomBlockContainer"] {
  padding:0 1.25rem 1rem !important;
  background:var(--page) !important; box-shadow:none !important;
}
[data-testid="stChatInput"] {
  width:min(100%,760px); margin:0 auto;
  background:#101216; border:1px solid rgba(255,255,255,.13);
  border-radius:15px; box-shadow:0 8px 34px rgba(0,0,0,.28),0 0 35px rgba(73,111,190,.055);
  transition:border-color .18s ease,box-shadow .18s ease;
}
[data-testid="stChatInput"] > div {
  background:#101216 !important; border-color:rgba(255,255,255,.13) !important;
  border-radius:14px !important;
}
[data-testid="stChatInput"]:focus-within {
  border-color:rgba(141,180,255,.38);
  box-shadow:0 8px 34px rgba(0,0,0,.3),0 0 0 1px rgba(141,180,255,.08),0 0 36px rgba(73,111,190,.1);
}
[data-testid="stChatInput"] textarea { color:#f3f4f6; }
[data-testid="stChatInput"] textarea::placeholder { color:#777f8a; }
[data-testid="stChatInputSubmitButton"] {
  color:#dce7ff !important; background:rgba(141,180,255,.12) !important;
  border:1px solid rgba(141,180,255,.22) !important; border-radius:8px !important;
}
[data-testid="stChatInputSubmitButton"]:disabled {
  color:#8d97a6 !important; background:rgba(255,255,255,.035) !important;
  border-color:rgba(255,255,255,.07) !important;
}
[data-testid="stBottomBlockContainer"]::after { content:none; display:none; }
[data-testid="stVerticalBlockBorderWrapper"] { border-color:rgba(255,255,255,.1) !important; border-radius:11px; }
[data-testid="stAlert"] {
  border:1px solid rgba(255,255,255,.08); border-radius:9px;
  background:rgba(16,18,22,.9);
}
[data-testid="stStatusWidget"] {
  border:1px solid rgba(255,255,255,.08); border-radius:10px;
  background:rgba(16,18,22,.92);
}
.auth-top,.workspace-header,.sidebar-brand { display:flex; align-items:center; justify-content:space-between; }
.brand-lockup { display:flex; gap:10px; align-items:center; color:#f3f4f6; font-size:13px; font-weight:700; letter-spacing:-.25px; }
.brand-symbol {
  width:30px; height:30px; display:grid; place-items:center; color:#bdd0f5;
  border:1px solid rgba(141,180,255,.28); border-radius:9px;
  background:linear-gradient(145deg,rgba(115,158,255,.16),rgba(115,158,255,.035));
}
.brand-symbol svg { width:16px; height:16px; }
.auth-top { max-width:1040px; margin:0 auto 1.4rem; }
.auth-top a { color:#a7afbd; font-size:12px; text-decoration:none; }
.auth-top a:hover { color:#fff; }
.st-key-auth-shell { max-width:460px; margin:clamp(1.4rem,5vh,3.8rem) auto 2rem; }
.auth-story { margin:0 auto 1.65rem; text-align:center; }
.auth-mark {
  width:48px; height:48px; display:grid; place-items:center; margin:0 auto 17px;
  color:#bdd0f5; border:1px solid rgba(141,180,255,.25); border-radius:15px;
  background:linear-gradient(145deg,rgba(115,158,255,.15),rgba(115,158,255,.035));
  box-shadow:0 0 42px rgba(79,119,197,.12);
}
.auth-mark svg { width:21px; height:21px; }
.auth-eyebrow,.small-label {
  color:#91a7cf; font-size:10px; font-weight:700; letter-spacing:1.35px; text-transform:uppercase;
}
.auth-story h1 {
  max-width:460px; margin:11px 0 9px; color:#f3f4f6;
  font:600 clamp(34px,4vw,42px)/1.12 Inter,Geist,'Segoe UI',sans-serif;
  letter-spacing:-1.9px;
}
.auth-story p { max-width:380px; margin:0 auto 12px; color:#9ba1ab; font-size:13px; line-height:1.7; }
.auth-card {
  margin-bottom:17px;
}
.auth-card h2 { margin:8px 0 6px; font-size:19px; letter-spacing:-.55px; color:#f2f3f5; }
.auth-card > p { margin-bottom:0; color:#9298a3; font-size:11px; line-height:1.65; }
.st-key-auth-fields {
  padding:22px 23px 18px; border:1px solid rgba(255,255,255,.095);
  border-radius:13px; background:rgba(16,18,22,.86);
  box-shadow:0 20px 70px rgba(0,0,0,.2);
}
[data-testid="stTextInput"] label { color:#b8bdc7; font-size:11px; }
.demo-account {
  display:flex; flex-direction:column; gap:4px; margin-top:16px; padding-top:14px;
  border-top:1px solid rgba(255,255,255,.07); color:#858c97; font-size:10px; line-height:1.5;
}
.demo-account strong { color:#abb2be; font-size:9px; font-weight:700; letter-spacing:.9px; }
.demo-account span { color:#d0d5df; }
.demo-account i { color:#69717d; font-style:normal; padding:0 4px; }
.demo-account small { color:#777f8a; font-size:9px; }
.auth-status,.service-status { display:inline-flex; align-items:center; gap:7px; color:#8f97a3; font-size:10px; }
.status-dot { width:6px; height:6px; display:inline-block; border-radius:50%; background:#63c69a; }
.status-dot.offline { background:#e2a56d; }
.workspace-header {
  max-width:820px; min-height:45px; margin:0 auto 1.2rem; padding:0 0 12px;
  border-bottom:1px solid rgba(255,255,255,.065);
}
.workspace-title { display:flex; align-items:center; gap:10px; font-size:14px; font-weight:600; letter-spacing:-.2px; }
.workspace-title .brand-symbol { width:28px; height:28px; }
.workspace-meta { display:flex; align-items:center; gap:16px; color:#9298a3; font-size:11px; }
.workspace-meta .customer { color:#c7cbd3; }
[data-testid="stMainBlockContainer"]:has(.welcome) { padding-bottom:2rem; }
.welcome {
  max-width:760px; margin:clamp(2rem,7vh,4.6rem) auto 1.55rem; text-align:center;
  animation:welcome-in .35s ease-out both;
}
.welcome.welcome-chat-header { margin:1.1rem auto 1.05rem; }
.welcome-chat-header .welcome-mark { width:40px; height:40px; margin-bottom:10px; }
.welcome-chat-header h1 { font-size:clamp(27px,2.8vw,34px); margin-bottom:6px; }
.welcome-chat-header > p { font-size:12px; }
@keyframes welcome-in { from { opacity:0; transform:translateY(7px); } to { opacity:1; transform:translateY(0); } }
.welcome-mark {
  width:48px; height:48px; margin:0 auto 16px; display:grid; place-items:center;
  color:#bdd0f5; border:1px solid rgba(141,180,255,.25); border-radius:15px;
  background:linear-gradient(145deg,rgba(115,158,255,.16),rgba(115,158,255,.035));
  box-shadow:0 0 48px rgba(79,119,197,.15);
}
.welcome-mark svg { width:21px; height:21px; }
.welcome-eyebrow { margin-bottom:9px; color:#9aa8c3; font-size:11px; letter-spacing:.1px; }
.welcome h1 { margin:0 0 10px; color:#f2f3f5; font-size:clamp(32px,3.4vw,39px); font-weight:550; letter-spacing:-1.7px; }
.welcome > p { max-width:540px; margin:0 auto; color:#979da7; font-size:13px; line-height:1.7; }
.suggestion-heading { max-width:820px; margin:0 auto 9px; color:#777f8a; font-size:9px; font-weight:700; letter-spacing:1.2px; text-align:left; text-transform:uppercase; }
.suggestion-card {
  min-height:79px; padding:12px 13px 9px; border:1px solid rgba(255,255,255,.085);
  border-bottom:0; border-radius:10px 10px 0 0; background:rgba(16,18,22,.72);
  transition:border-color .18s ease,background .18s ease,transform .18s ease;
}
.suggestion-card:hover { border-color:rgba(141,180,255,.26); background:rgba(20,23,29,.88); transform:translateY(-1px); }
.suggestion-icon { display:flex; align-items:center; gap:8px; margin:0 0 2px; color:#d4d8e0; font-size:12px; font-weight:600; }
.suggestion-icon svg { width:15px; height:15px; color:#9eb8ea; }
.suggestion-description { min-height:27px; color:#858c97; font-size:10px; line-height:1.5; }
.stHorizontalBlock:has(.suggestion-card) [data-testid="stButton"] { margin-top:-1px; }
.suggestion-card [data-testid="stButton"] button {
  min-height:34px; border-color:rgba(255,255,255,.085); border-radius:0 0 10px 10px;
  background:rgba(16,18,22,.72); color:#a8b0bd; font-size:10px;
}
.stHorizontalBlock:has(.suggestion-card) [data-testid="stButton"] button:hover {
  color:#dbe5f6; background:rgba(30,39,55,.9);
}
.history-label { margin:18px 0 7px; color:#777f8a; font-size:9px; font-weight:700; letter-spacing:1.1px; }
.history-item {
  overflow:hidden; padding:7px 8px; border-radius:5px; color:#b6bbc4;
  font-size:10px; line-height:1.5; text-overflow:ellipsis; white-space:nowrap;
}
.history-item:hover { background:rgba(255,255,255,.035); }
.sidebar-current {
  display:flex; align-items:center; gap:9px; margin:1.3rem 0 1.65rem; padding:9px 10px;
  border:1px solid rgba(141,180,255,.13); border-radius:8px;
  color:#dce4f2; background:rgba(141,180,255,.07); font-size:11px; font-weight:550;
}
.sidebar-current svg { width:14px; height:14px; color:#a9c2ed; }
.sidebar-section { margin:0 0 7px; color:#717986; font-size:9px; font-weight:700; letter-spacing:1.1px; }
.sidebar-empty { padding:7px 2px; color:#737b86; font-size:10px; }
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"]:has(.st-key-sidebar-footer) {
  min-height:calc(100dvh - 5.75rem);
}
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(.st-key-sidebar-footer) {
  margin-top:auto;
}
.st-key-sidebar-footer {
  padding-top:12px; background:linear-gradient(180deg,rgba(11,12,16,0),rgba(11,12,16,.98) 20%);
}
.st-key-sidebar-footer [data-testid="stButton"] button { background:transparent; border-color:transparent; color:#9298a3; }
.st-key-sidebar-footer [data-testid="stButton"] button:hover { color:#f0f2f5; background:rgba(255,255,255,.035); }
.profile-row { display:flex; align-items:center; gap:10px; margin-bottom:8px; }
.profile-avatar {
  width:29px; height:29px; display:grid; place-items:center; border-radius:9px;
  border:1px solid rgba(141,180,255,.22); background:rgba(101,137,202,.14);
  color:#d1ddf5; font-size:11px; font-weight:600;
}
.profile-copy { min-width:0; }
.profile-name { overflow:hidden; color:#e2e4e9; font-size:11px; font-weight:600; text-overflow:ellipsis; white-space:nowrap; }
.profile-id { color:#777f8a; font-size:9px; }
.source-heading { margin:5px 0 8px; color:#9098a4; font-size:9px; font-weight:700; letter-spacing:1px; text-transform:uppercase; }
.source-line { padding:5px 0; color:#aab1bd; font-size:10px; line-height:1.5; }
.source-line strong { color:#d0d5de; font-weight:600; }
.pending-title { margin:0 0 6px; color:#f0f1f3; font-size:14px; font-weight:600; }
.pending-copy { margin-bottom:17px; color:#969da8; font-size:11px; line-height:1.6; }
.pending-fields { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; margin-bottom:16px; }
.pending-field { padding:10px; border:1px solid rgba(255,255,255,.065); border-radius:6px; background:rgba(0,0,0,.12); }
.pending-field span { display:block; margin-bottom:4px; color:#7f8792; font-size:9px; text-transform:uppercase; letter-spacing:.6px; }
.pending-field strong { color:#d9dce2; font-size:11px; font-weight:500; overflow-wrap:anywhere; }
.simulated-note { margin:0 0 14px; color:#d8b27f; font-size:10px; }
@media(max-width:780px) {
  [data-testid="stMainBlockContainer"] { padding:3.6rem 1.2rem 7rem; }
  .st-key-auth-shell { margin-top:1rem; }
  .welcome { margin-top:4vh; }
  .workspace-header { gap:10px; }
  .workspace-meta { gap:8px; }
}
@media(max-width:560px) {
  [data-testid="stMainBlockContainer"] { padding:3.25rem 1rem 7rem; }
  [data-testid="stMainBlockContainer"]:has(.welcome) { padding:4.25rem 1rem 0; }
  [data-testid="stMainBlockContainer"]:has(.welcome) .suggestion-description { display:none; }
  .welcome.welcome-chat-header { margin:1rem auto .75rem; }
  .auth-top { margin-bottom:1.5rem; }
  .st-key-auth-shell { margin-top:.25rem; margin-bottom:1rem; }
  .st-key-auth-fields { padding:17px 15px 12px; }
  .auth-story { margin-bottom:1.25rem; }
  .auth-story h1 { font-size:35px; letter-spacing:-1.6px; }
  .workspace-header { align-items:flex-start; flex-direction:column; gap:9px; }
  .workspace-meta { width:100%; justify-content:space-between; }
  .welcome { margin:1rem auto .85rem; }
  .welcome h1 { font-size:31px; letter-spacing:-1.3px; }
  .suggestion-card { min-height:54px; padding:10px 11px 7px; }
  .suggestion-icon { font-size:11px; }
  [data-testid="stChatMessage"] { gap:9px; }
  [data-testid="stChatMessageContent"] { font-size:14px; }
  .pending-fields { grid-template-columns:1fr; }
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {
    max-width:85%;
  }
  [data-testid="stBottomBlockContainer"] { padding:0 .7rem .75rem !important; }
}
@media(prefers-reduced-motion:reduce) {
  .typing-indicator i { animation:none; opacity:.75; }
}
</style>
"""

_ICONS = {
    "spark": '<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z"/><path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z"/>',
    "support": '<path d="M4 13v-1a8 8 0 0 1 16 0v1"/><rect x="3" y="12" width="4" height="7" rx="2"/><rect x="17" y="12" width="4" height="7" rx="2"/><circle cx="12" cy="10" r="2.5"/><path d="M7.5 20a4.5 4.5 0 0 1 9 0"/><path d="M19 19a6 6 0 0 1-6 4h-1"/>',
    "chat": '<path d="M20 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z"/>',
    "box": '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="M3 8v9l9 5 9-5V8"/><path d="M12 13v9"/>',
    "return": '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-2"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    "card": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18"/><path d="M7 15h3"/>',
}


def icon(name: str, size: int = 16) -> str:
    """Return a small, decorative inline SVG icon."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{_ICONS[name]}</svg>'
    )


def apply_styles() -> None:
    st.markdown(_STYLE, unsafe_allow_html=True)


def render_auth_header() -> None:
    st.markdown(
        f'<div class="auth-top"><div class="brand-lockup"><span class="brand-symbol">{icon("spark")}</span>'
        'Demo Store Support</div><a href="/">← Back to home</a></div>',
        unsafe_allow_html=True,
    )


def render_auth_story(service_online: bool) -> None:
    status_class = "" if service_online else "offline"
    status_label = "Support service available" if service_online else "Support service unavailable"
    st.markdown(
        f'<div class="auth-story"><div class="auth-mark">{icon("spark", 21)}</div>'
        '<div class="auth-eyebrow">PERSONAL SHOPPING SUPPORT</div>'
        '<h1>Welcome back.</h1>'
        '<p>Your intelligent shopping assistant awaits.</p>'
        f'<div class="auth-status"><i class="status-dot {status_class}"></i>{status_label}</div></div>',
        unsafe_allow_html=True,
    )


def render_auth_card_heading() -> None:
    st.markdown(
        '<div class="auth-card"><div class="small-label">CUSTOMER ACCESS</div>'
        '<h2>Sign in to continue</h2>'
        '<p>Use your demo customer ID and PIN to open your private support session.</p></div>',
        unsafe_allow_html=True,
    )


def render_workspace_header(customer_name: str, service_online: bool) -> None:
    status_class = "" if service_online else "offline"
    status_label = "Online" if service_online else "Service unavailable"
    st.markdown(
        f'<div class="workspace-header"><div class="workspace-title">'
        f'<span class="brand-symbol">{icon("support", 18)}</span>Store support assistant</div>'
        f'<div class="workspace-meta"><span class="service-status"><i class="status-dot {status_class}"></i>{status_label}</span>'
        f'<span class="customer">{escape(customer_name)}</span></div></div>',
        unsafe_allow_html=True,
    )


def render_welcome(show_suggestions: bool = True) -> str | None:
    welcome_class = "welcome" if show_suggestions else "welcome welcome-chat-header"
    st.markdown(
        f'<div class="{welcome_class}"><div class="welcome-mark">{icon("spark", 21)}</div>'
        '<div class="welcome-eyebrow">Welcome to your AI shopping assistant</div>'
        '<h1>How can I assist you?</h1>'
        '<p>Get personalized answers about your orders, products, returns and refunds.</p></div>',
        unsafe_allow_html=True,
    )
    if not show_suggestions:
        return None

    st.markdown('<div class="suggestion-heading">TRY A QUESTION</div>', unsafe_allow_html=True)
    suggestions = [
        ("order", "Where is my order?", "Track the latest delivery update.", "box"),
        ("return", "Why can't I return my product?", "Check eligibility and the relevant policy.", "return"),
        ("product", "Is this product available?", "Check current stock by product or SKU.", "search"),
    ]
    selected = None
    columns = st.columns(3, gap="small")
    for column, suggestion in zip(columns, suggestions):
        key, title, description, glyph = suggestion
        with column:
            st.markdown(
                f'<div class="suggestion-card"><div class="suggestion-icon">{icon(glyph)}{escape(title)}</div>'
                f'<div class="suggestion-description">{escape(description)}</div></div>',
                unsafe_allow_html=True,
            )
            if st.button("Ask this", key=f"suggestion-{key}", use_container_width=True):
                selected = title
    return selected


def _date_label(value: str | None) -> str:
    if not value:
        return "RECENT"
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    except (TypeError, ValueError):
        return "RECENT"
    today = datetime.now().astimezone().date()
    if timestamp.date() == today:
        return "TODAY"
    if timestamp.date() == today - timedelta(days=1):
        return "YESTERDAY"
    return timestamp.strftime("%b %d").upper()


def render_sidebar(session: dict, messages: list[dict]) -> bool:
    signed_out = False
    with st.sidebar:
        st.markdown(
            f'<div class="sidebar-brand"><div class="brand-lockup"><span class="brand-symbol">{icon("spark")}</span>'
            'Demo Store Support</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="sidebar-current">{icon("chat", 14)}<span>Chat</span></div>'
            '<div class="sidebar-section">RECENT MESSAGES</div>',
            unsafe_allow_html=True,
        )
        user_messages = [
            message for message in messages if message.get("role") == "user"
        ][-8:]
        if not user_messages:
            st.markdown('<div class="sidebar-empty">No messages yet</div>', unsafe_allow_html=True)
        else:
            grouped: dict[str, list[str]] = {}
            for message in user_messages:
                label = _date_label(message.get("created_at"))
                grouped.setdefault(label, []).append(message.get("content", ""))
            for label, prompts in grouped.items():
                st.markdown(
                    f'<div class="history-label">{escape(label)}</div>',
                    unsafe_allow_html=True,
                )
                for prompt in prompts:
                    summary = prompt.strip().replace("\n", " ")
                    if len(summary) > 54:
                        summary = summary[:51].rstrip() + "…"
                    st.markdown(
                        f'<div class="history-item" title="{escape(prompt, quote=True)}">{escape(summary)}</div>',
                        unsafe_allow_html=True,
                    )
        customer_name = session.get("customer_name", "Customer")
        customer_id = session.get("customer_id", "")
        initials = "".join(part[0] for part in customer_name.split()[:2]).upper() or "C"
        with st.container(key="sidebar-footer"):
            st.markdown(
                f'<div class="profile-row"><div class="profile-avatar">{escape(initials)}</div>'
                f'<div class="profile-copy"><div class="profile-name">{escape(customer_name)}</div>'
                f'<div class="profile-id">{escape(customer_id)}</div></div></div>',
                unsafe_allow_html=True,
            )
            signed_out = st.button("Sign out", use_container_width=True)
    return signed_out


def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    with st.expander(f"Sources · {len(sources)}", expanded=False):
        for source in sources:
            source_type = source.get("type")
            reference = source.get("reference")
            if source_type == "policy":
                title = source.get("title") or reference or "Policy"
                details = " · ".join(
                    value
                    for value in (source.get("section"), source.get("version"))
                    if value
                )
                st.markdown(
                    f'<div class="source-line"><strong>Policy</strong> · {escape(str(title))}'
                    f'{(" · " + escape(details)) if details else ""}</div>',
                    unsafe_allow_html=True,
                )
            elif source_type == "database":
                st.markdown(
                    f'<div class="source-line"><strong>Store record</strong> · {escape(str(reference or "Record"))}</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.caption(str(reference or source_type or "Reference"))


def render_pending_action(action: dict) -> str | None:
    amount = f'{action["currency"]} {action["amount_minor"] / 100:.2f}'
    order_id = action.get("order_id")
    expires_at = action.get("expires_at")
    with st.container(border=True):
        st.markdown(
            '<div class="pending-title">Confirm simulated refund request</div>'
            '<div class="pending-copy">Review the details before continuing. Nothing is submitted until you confirm.</div>'
            f'<div class="pending-fields">'
            f'<div class="pending-field"><span>Item</span><strong>{escape(str(action.get("item", "—")))}</strong></div>'
            f'<div class="pending-field"><span>Amount</span><strong>{escape(amount)}</strong></div>'
            f'<div class="pending-field"><span>Order</span><strong>{escape(str(order_id or "Not provided"))}</strong></div>'
            f'<div class="pending-field"><span>Reason</span><strong>{escape(str(action.get("reason", "—")))}</strong></div>'
            '</div>'
            '<div class="simulated-note">SIMULATED · No payment is taken and no money is transferred.</div>',
            unsafe_allow_html=True,
        )
        if expires_at:
            st.caption(f"Confirmation expires at {expires_at}.")
        confirm_col, cancel_col = st.columns(2)
        if confirm_col.button("Confirm request", type="primary", use_container_width=True):
            return "confirm"
        if cancel_col.button("Cancel request", use_container_width=True):
            return "cancel"
    return None
