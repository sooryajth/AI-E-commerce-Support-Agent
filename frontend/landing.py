"""Marketing landing page for the Streamlit support assistant."""

import streamlit as st


_STYLE = """
<style>
:root {
  color-scheme: dark;
  --page: #090a0d;
  --panel: #101216;
  --panel-2: #14171c;
  --line: rgba(255,255,255,.085);
  --text: #f3f4f6;
  --muted: #9298a3;
  --blue: #8db4ff;
  --blue-strong: #75a4ff;
}
html { scroll-behavior: smooth; }
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  *, *::before, *::after { animation-duration: .01ms !important; transition-duration: .01ms !important; }
}
.stApp { background: var(--page); color: var(--text); font-family: Inter, Geist, 'Segoe UI', sans-serif; }
[data-testid="stHeader"] { display: none; }
[data-testid="stToolbar"], footer, #MainMenu { visibility: hidden; }
[data-testid="stMainBlockContainer"] { max-width: 100% !important; padding: 0 0 1rem !important; }
.block-container { max-width: 100% !important; }
.landing { overflow: hidden; }
.site-nav {
  height: 72px; display:flex; align-items:center; justify-content:space-between;
  max-width: 1180px; margin:0 auto; padding:0 28px;
  border-bottom:1px solid var(--line); position:relative; z-index:2;
}
.landing a { text-decoration:none !important; }
.landing a.brand { display:flex; gap:11px; align-items:center; color:var(--text) !important; font:700 14px 'Manrope',sans-serif; letter-spacing:-.3px; }
.brand-mark { width:27px;height:27px;border:1px solid rgba(141,180,255,.5);border-radius:8px;display:grid;place-items:center;background:linear-gradient(145deg,rgba(115,158,255,.22),rgba(115,158,255,.04)); }
.brand-mark svg { width:16px;height:16px; }
.nav-links { display:flex;gap:32px;align-items:center; }
.nav-links a,.nav-github { color:#a0a5ae;text-decoration:none;font-size:12px;transition:color .18s ease; }
.nav-links a:hover,.nav-github:hover { color:#fff; }
.nav-right { display:flex;align-items:center;gap:20px; }
.landing a.nav-cta { color:#101318 !important;background:#eef2f8;padding:10px 15px;border-radius:6px;font-size:12px;font-weight:700;transition:transform .18s ease,background .18s ease; }
.nav-cta:hover,.button-primary:hover { background:#fff;transform:translateY(-1px); }
.hero { position:relative;max-width:1180px;margin:0 auto;padding:96px 28px 98px;display:grid;grid-template-columns: 1.08fr .92fr;gap:68px;align-items:center; }
.hero:before { content:"";position:absolute;z-index:0;width:650px;height:460px;right:5%;top:-200px;pointer-events:none;background:radial-gradient(ellipse,rgba(69,111,205,.14),rgba(20,35,67,.045) 42%,transparent 72%); }
.hero-copy,.hero-preview { position:relative;z-index:1; }
.eyebrow { display:flex;align-items:center;gap:9px;color:#aab8d4;font-size:10px;font-weight:700;letter-spacing:1.55px;text-transform:uppercase; }
.eyebrow-dot { width:6px;height:6px;border-radius:50%;background:#83aaff;box-shadow:0 0 12px rgba(131,170,255,.8); }
h1,h2,h3,p { margin-top:0; }
.hero h1 { font:600 clamp(43px,4.5vw,56px)/1.07 'Manrope',sans-serif;letter-spacing:-3.2px;margin:22px 0 19px;max-width:560px; }
.hero h1 span { color:#a4bce9; }
.hero-sub { color:#9ba1ab;font-size:15px;line-height:1.8;max-width:485px;margin-bottom:27px; }
.hero-actions { display:flex;gap:11px;align-items:center; }
.button-primary,.button-secondary { display:inline-flex;align-items:center;justify-content:center;gap:9px;border-radius:6px;padding:12px 17px;font-size:12px;font-weight:700;transition:all .18s ease; }
.landing a.button-primary { background:#eef2f8;color:#101318 !important; }
.button-primary svg { width:14px;height:14px; }
.landing a.button-secondary { border:1px solid rgba(255,255,255,.12);color:#e0e3e9 !important;background:rgba(255,255,255,.025); }
.button-secondary:hover { border-color:rgba(255,255,255,.25);background:rgba(255,255,255,.06); }
.demo-note { margin-top:19px;color:#777e89;font-size:10px;display:flex;align-items:center;gap:7px; }
.demo-note svg { width:13px;height:13px; }
.chat-window { border:1px solid rgba(255,255,255,.12);border-radius:11px;background:linear-gradient(150deg,rgba(22,25,31,.97),rgba(13,15,19,.98));box-shadow:0 28px 100px rgba(0,0,0,.45),0 0 80px rgba(69,111,205,.055);overflow:hidden; }
.chat-top { display:flex;align-items:center;justify-content:space-between;padding:15px 19px;border-bottom:1px solid var(--line); }
.chat-title { display:flex;align-items:center;gap:10px;font-size:12px;font-weight:600; }
.assistant-icon { width:27px;height:27px;border-radius:8px;display:grid;place-items:center;border:1px solid rgba(141,180,255,.22);background:rgba(102,143,224,.13);color:#b4ccff; }
.assistant-icon svg { width:15px;height:15px; }
.demo-pill { color:#a8b9db;border:1px solid rgba(141,180,255,.2);background:rgba(141,180,255,.07);font-size:9px;padding:5px 8px;border-radius:20px;letter-spacing:.35px; }
.chat-body { padding:21px 20px 14px; }
.chat-label { color:#757c87;font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px; }
.customer-bubble { margin:0 0 18px auto;padding:11px 13px;background:#1a1e25;border:1px solid rgba(255,255,255,.07);border-radius:9px 3px 9px 9px;max-width:86%;color:#e5e7eb;font-size:12px;line-height:1.6; }
.assistant-row { display:flex;gap:10px;align-items:flex-start; }
.assistant-row .assistant-icon { flex:0 0 27px; }
.assistant-bubble { color:#c8cbd2;font-size:11px;line-height:1.75; }
.assistant-bubble strong { color:#f0f1f3;font-weight:600; }
.evidence-list { display:flex;gap:7px;flex-wrap:wrap;margin:15px 0 0 37px; }
.evidence { display:inline-flex;align-items:center;gap:5px;color:#98a0ac;border:1px solid rgba(255,255,255,.08);background:rgba(255,255,255,.025);padding:6px 8px;border-radius:5px;font-size:9px; }
.evidence svg { width:11px;height:11px;color:#8eb3ff; }
.chat-bottom { border-top:1px solid var(--line);padding:13px 19px;display:flex;align-items:center;justify-content:space-between;color:#626974;font-size:9px; }
.chat-bottom span:last-child { display:flex;gap:6px;align-items:center; }
.status-light { width:5px;height:5px;border-radius:50%;background:#74c6a0; }
.section { max-width:1180px;margin:0 auto;padding:82px 28px; }
.section-divider { border-top:1px solid var(--line); }
.section-kicker { color:#8395b8;font-size:10px;font-weight:700;letter-spacing:1.3px;text-transform:uppercase;margin-bottom:13px; }
.section-heading { display:flex;justify-content:space-between;align-items:flex-end;gap:24px;margin-bottom:32px; }
.section-heading h2,.cta-copy h2 { font:600 clamp(29px,3.8vw,42px)/1.15 'Manrope',sans-serif;letter-spacing:-1.7px;margin:0;color:#f0f1f3; }
.section-heading p { max-width:360px;color:#858b95;font-size:12px;line-height:1.7;margin:0; }
.feature-grid { display:grid;grid-template-columns:repeat(3,1fr);gap:12px; }
.feature-card { min-height:186px;padding:21px 21px 17px;background:linear-gradient(145deg,rgba(19,22,27,.88),rgba(13,15,19,.96));border:1px solid var(--line);border-radius:8px;position:relative;overflow:hidden;transition:border-color .2s ease,transform .2s ease,background .2s ease; }
.feature-card:hover { border-color:rgba(141,180,255,.27);transform:translateY(-3px);background:#12151a; }
.feature-card.wide { grid-column:span 2;display:grid;grid-template-columns:1fr .85fr;gap:15px;align-items:center; }
.feature-icon { width:30px;height:30px;display:grid;place-items:center;border-radius:7px;color:#adc4f4;background:rgba(114,151,219,.1);border:1px solid rgba(141,180,255,.13);margin-bottom:18px; }
.feature-icon svg { width:16px;height:16px; }
.feature-card h3 { font:600 13px 'Manrope',sans-serif;color:#e5e7eb;margin-bottom:7px;letter-spacing:-.2px; }
.feature-card p { color:#898f99;font-size:10px;line-height:1.65;margin:0;max-width:300px; }
.mini-status { display:flex;flex-direction:column;gap:7px;border:1px solid rgba(255,255,255,.065);background:rgba(5,7,10,.34);padding:11px;border-radius:6px; }
.mini-status div { display:flex;align-items:center;justify-content:space-between;color:#9299a3;font-size:9px; }
.mini-status b { font-size:9px;color:#c5d3eb;font-weight:500; }
.mini-status .mini-line { height:3px;border-radius:4px;background:linear-gradient(90deg,#789fe9 65%,#282d35 65%);margin-top:4px; }
.context-visual { position:absolute;right:16px;bottom:15px;display:flex;gap:4px; }
.context-visual span { display:block;width:25px;height:4px;border-radius:4px;background:#34405a; }
.context-visual span:nth-child(2) { width:39px;background:#627eae; }
.context-visual span:nth-child(3) { width:17px;background:#435b82; }
.policy-visual { margin-top:14px;border-left:1px solid rgba(141,180,255,.38);padding:1px 0 1px 9px;color:#838c9c;font-size:9px;line-height:1.7; }
.policy-visual strong { color:#b9c9e6;font-weight:500; }
.workflow-wrap { padding:27px 22px 22px;border:1px solid var(--line);border-radius:8px;background:linear-gradient(140deg,rgba(18,21,26,.88),rgba(12,14,18,.96)); }
.workflow { display:grid;grid-template-columns:repeat(6,1fr);align-items:start;gap:0; }
.flow-step { text-align:center;position:relative;padding:0 6px; }
.flow-step:not(:last-child):after { content:"";position:absolute;top:17px;left:calc(50% + 19px);width:calc(100% - 38px);height:1px;background:linear-gradient(90deg,rgba(126,161,225,.52),rgba(126,161,225,.16)); }
.flow-node { margin:0 auto 13px;width:35px;height:35px;border-radius:10px;border:1px solid rgba(141,180,255,.2);background:#151a22;color:#aec7fa;display:grid;place-items:center;position:relative;z-index:1;box-shadow:0 0 0 5px #111419; }
.flow-step:nth-child(3) .flow-node:after { content:"";position:absolute;right:-2px;top:-2px;width:5px;height:5px;border-radius:50%;background:#8db4ff;box-shadow:0 0 0 0 rgba(141,180,255,.48);animation:signal 2.2s ease-out infinite; }
@keyframes signal { 0% { box-shadow:0 0 0 0 rgba(141,180,255,.48); } 75%,100% { box-shadow:0 0 0 7px rgba(141,180,255,0); } }
.flow-node svg { width:16px;height:16px; }
.flow-step h3 { color:#d5d8de;font:600 10px 'Manrope',sans-serif;margin-bottom:6px; }
.flow-step p { color:#777f8a;font-size:9px;line-height:1.5;margin:0 auto;max-width:125px; }
.flow-caption { border-top:1px solid var(--line);margin-top:22px;padding-top:14px;color:#737b86;font-size:9px;line-height:1.6; }
.tech-section { display:grid;grid-template-columns:.75fr 1.25fr;align-items:center;gap:70px; }
.tech-section .section-heading { display:block;margin:0; }
.tech-section .section-heading h2 { max-width:330px; }
.tech-section .section-heading p { margin-top:13px; }
.tech-list { display:grid;grid-template-columns:repeat(4,1fr);gap:0 12px;border-top:1px solid var(--line); }
.tech-item { min-height:52px;display:flex;align-items:center;gap:9px;border-bottom:1px solid var(--line);color:#c3c6cd;font-size:10px; }
.tech-mark { width:21px;height:21px;display:grid;place-items:center;color:#8d97a6;font:700 9px 'Manrope',sans-serif; }
.tech-item:last-child { grid-column:span 1; }
.cta-section { position:relative;max-width:1180px;margin:0 auto;padding:76px 28px 85px;text-align:center;overflow:hidden; }
.cta-section:before { content:"";position:absolute;width:570px;height:260px;left:50%;top:10px;transform:translateX(-50%);background:radial-gradient(ellipse,rgba(84,127,218,.16),rgba(35,52,84,.05) 45%,transparent 72%);pointer-events:none; }
.cta-copy { position:relative; }
.cta-copy h2 { font-size:38px; }
.cta-copy p { color:#8b919b;font-size:12px;line-height:1.7;max-width:490px;margin:13px auto 22px; }
.cta-link { display:inline-flex; }
.site-footer { max-width:1180px;margin:0 auto;border-top:1px solid var(--line);padding:22px 28px 30px;display:flex;justify-content:space-between;gap:24px;align-items:center;color:#747b85;font-size:9px; }
.footer-brand { color:#d4d7de;font-size:10px;font-weight:700; }
.footer-description { margin-top:5px;max-width:390px;line-height:1.6; }
.footer-meta { text-align:right;line-height:1.8; }
@media(max-width:850px) {
 .hero { grid-template-columns:1fr;gap:42px;padding-top:74px;padding-bottom:72px; }
 .hero-copy { max-width:650px; }
 .hero-preview { max-width:650px;width:100%;margin:0 auto; }
 .tech-section { grid-template-columns:1fr;gap:30px; }
 .tech-section .section-heading { max-width:600px; }
}
@media(max-width:640px) {
 .site-nav { height:62px;padding:0 18px; }
 .nav-links { display:none; }
 .nav-right { gap:0; }
 .nav-cta { padding:9px 11px;font-size:10px; }
 .hero { padding:64px 19px 60px;gap:34px; }
 .hero h1 { letter-spacing:-2.3px;font-size:clamp(39px,11vw,56px); }
 .hero-sub { font-size:13px; }
 .chat-body { padding:17px 14px 13px; }
 .chat-top,.chat-bottom { padding-left:14px;padding-right:14px; }
 .evidence-list { margin-left:0; }
 .section { padding:62px 19px; }
 .section-heading { display:block;margin-bottom:23px; }
 .section-heading p { margin-top:11px; }
 .feature-grid { grid-template-columns:1fr; }
 .feature-card,.feature-card.wide { grid-column:auto;min-height:165px;display:block; }
 .feature-card.wide { display:grid;grid-template-columns:1fr; }
 .mini-status { margin-top:14px; }
 .workflow-wrap { padding:20px 15px; }
 .workflow { grid-template-columns:1fr;gap:0; }
 .flow-step { display:grid;grid-template-columns:36px 1fr;grid-template-rows:auto auto;column-gap:13px;text-align:left;padding:0 0 17px; }
 .flow-step:not(:last-child):after { top:35px;left:17px;width:1px;height:calc(100% - 35px);background:linear-gradient(180deg,rgba(126,161,225,.45),rgba(126,161,225,.1)); }
 .flow-node { grid-row:1 / span 2;margin:0; }
 .flow-step h3 { align-self:end;margin:2px 0 4px; }
 .flow-step p { max-width:none;margin:0; }
 .tech-list { grid-template-columns:repeat(2,1fr); }
 .cta-section { padding:58px 19px 66px; }
 .cta-copy h2 { font-size:31px; }
 .site-footer { padding:20px 19px 26px;align-items:flex-start;flex-direction:column; }
 .footer-meta { text-align:left; }
}
</style>
"""


def _icon(name: str, size: int = 16) -> str:
    paths = {
        "spark": '<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z"/><path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z"/>',
        "arrow": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
        "check": '<path d="m5 12 4 4L19 6"/>',
        "lock": '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
        "box": '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="M3 8v9l9 5 9-5V8"/><path d="M12 13v9"/>',
        "chat": '<path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z"/>',
        "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
        "book": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/>',
        "card": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18"/><path d="M7 15h3"/>',
        "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
        "user": '<path d="M20 21a8 8 0 0 0-16 0"/><circle cx="12" cy="8" r="5"/>',
        "brain": '<path d="M12 18V5"/><path d="M15 13a4.2 4.2 0 0 0 4-4 4 4 0 0 0-4-4 4 4 0 0 0-7 1 4 4 0 0 0-3 6 4 4 0 0 0 3 7"/><path d="M12 18a4 4 0 0 0 7-2 4 4 0 0 0 0-7"/>',
        "workflow": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><path d="M10 6h4a2 2 0 0 1 2 2v6"/><path d="M7 10v4a2 2 0 0 0 2 2h5"/>',
        "server": '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01M11 7.5h6M11 16.5h6"/>',
    }
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{paths[name]}</svg>'
    )


def render_landing() -> None:
    """Render the product landing page; CTAs hand off to the existing sign-in view."""
    st.markdown(_STYLE, unsafe_allow_html=True)
    arrow = _icon("arrow", 14)
    check = _icon("check", 11)
    sparkle = _icon("spark", 16)

    page = f"""
        <div class="landing">
          <nav class="site-nav" aria-label="Main navigation">
            <a class="brand" href="#top">
              <span class="brand-mark">{sparkle}</span> Demo Store Support
            </a>
            <div class="nav-links">
              <a href="#features">Features</a><a href="#workflow">How it works</a><a href="#technology">Technology</a>
            </div>
            <div class="nav-right"><a class="nav-cta" href="?assistant=1#assistant">Launch Assistant {arrow}</a></div>
          </nav>
          <main id="top">
            <section class="hero">
              <div class="hero-copy">
                <div class="eyebrow"><span class="eyebrow-dot"></span>The next generation of customer support</div>
                <h1>Customer support.<br><span>Powered by intelligence.</span></h1>
                <p class="hero-sub">Get instant, personalized answers about your orders, returns, refunds and products through an intelligent AI assistant grounded in real business data.</p>
                <div class="hero-actions">
                  <a class="button-primary" href="?assistant=1#assistant">Launch Assistant {arrow}</a>
                  <a class="button-secondary" href="#features">Explore Features</a>
                </div>
                <div class="demo-note">{_icon("lock", 13)} Private by design <span>·</span> Sample store data</div>
              </div>
              <div class="hero-preview">
                <div class="chat-window" aria-label="Sample customer support conversation">
                  <div class="chat-top">
                    <div class="chat-title"><span class="assistant-icon">{sparkle}</span> Store support</div>
                    <span class="demo-pill">DEMO · SAMPLE DATA</span>
                  </div>
                  <div class="chat-body">
                    <div class="chat-label">You</div>
                    <div class="customer-bubble">Why can't I return my order?</div>
                    <div class="chat-label">Assistant</div>
                    <div class="assistant-row">
                      <span class="assistant-icon">{sparkle}</span>
                      <div class="assistant-bubble">Your order was delivered <strong>13 days ago</strong>. According to our sample return policy, the return window is <strong>7 days</strong>. Your order is no longer eligible for a standard return.</div>
                    </div>
                    <div class="evidence-list">
                      <span class="evidence">{check} Order information retrieved</span>
                      <span class="evidence">{check} Relevant policy retrieved</span>
                      <span class="evidence">{check} Eligibility verified</span>
                    </div>
                  </div>
                  <div class="chat-bottom"><span>Demonstration only · fictional customer and order</span><span><i class="status-light"></i> Grounded response</span></div>
                </div>
              </div>
            </section>

            <section class="section section-divider" id="features">
              <div class="section-heading">
                <div><div class="section-kicker">Thoughtful by design</div><h2>More than a chatbot.</h2></div>
                <p>Purpose-built support workflows that connect natural conversation to the data and policies behind every answer.</p>
              </div>
              <div class="feature-grid">
                <article class="feature-card wide">
                  <div><span class="feature-icon">{_icon("box")}</span><h3>Intelligent order tracking</h3><p>Retrieve accurate order details and delivery status directly from customer-scoped records.</p></div>
                  <div class="mini-status"><div><span>ORD-1001</span><b>In transit</b></div><div><span>Latest update</span><b>Out for delivery</b></div><div class="mini-line"></div></div>
                </article>
                <article class="feature-card">
                  <span class="feature-icon">{_icon("chat")}</span><h3>Context-aware conversations</h3><p>Understand natural language, remember recent messages and handle follow-up questions.</p>
                  <div class="context-visual"><span></span><span></span><span></span></div>
                </article>
                <article class="feature-card">
                  <span class="feature-icon">{_icon("database")}</span><h3>Data-backed answers</h3><p>Ground responses in customer-specific business records. If evidence is missing, say so.</p>
                </article>
                <article class="feature-card">
                  <span class="feature-icon">{_icon("book")}</span><h3>Intelligent policy retrieval</h3><p>Find relevant policy passages with retrieval-augmented generation and source references.</p>
                  <div class="policy-visual">RETURN POLICY · V1<br><strong>“Items may be returned within the stated return window...”</strong></div>
                </article>
                <article class="feature-card">
                  <span class="feature-icon">{_icon("card")}</span><h3>Smart refund workflows</h3><p>Check eligibility with deterministic rules. Every simulated request requires your confirmation.</p>
                </article>
                <article class="feature-card">
                  <span class="feature-icon">{_icon("search")}</span><h3>Product availability</h3><p>Check product details and inventory through integrated, typed support tools.</p>
                </article>
              </div>
            </section>

            <section class="section section-divider" id="workflow">
              <div class="section-heading">
                <div><div class="section-kicker">A clear path to an answer</div><h2>From question to resolution.</h2></div>
                <p>Each step connects the conversation to trusted business data, with explicit controls around sensitive actions.</p>
              </div>
              <div class="workflow-wrap">
                <div class="workflow">
                  <div class="flow-step"><span class="flow-node">{_icon("chat")}</span><h3>Customer question</h3><p>Session-scoped message</p></div>
                  <div class="flow-step"><span class="flow-node">{_icon("brain")}</span><h3>LLM understanding</h3><p>Intent and entity extraction</p></div>
                  <div class="flow-step"><span class="flow-node">{_icon("workflow")}</span><h3>LangGraph routing</h3><p>Route to the right workflow</p></div>
                  <div class="flow-step"><span class="flow-node">{_icon("server")}</span><h3>Database + RAG</h3><p>MCP tools, SQLite and policy search</p></div>
                  <div class="flow-step"><span class="flow-node">{_icon("check")}</span><h3>Business logic</h3><p>Verify evidence and eligibility</p></div>
                  <div class="flow-step"><span class="flow-node">{sparkle}</span><h3>Verified response</h3><p>Answer with source context</p></div>
                </div>
                <div class="flow-caption">Refund requests are evaluated with deterministic rules and only recorded after explicit confirmation. No payment is taken and no money is transferred.</div>
              </div>
            </section>

            <section class="section section-divider" id="technology">
              <div class="tech-section">
                <div class="section-heading">
                  <div class="section-kicker">The tools behind the conversation</div><h2>Built with a modern AI stack.</h2>
                  <p>Open-source building blocks orchestrated locally, with a clear boundary between the interface and support services.</p>
                </div>
                <div class="tech-list" aria-label="Technology stack">
                  <div class="tech-item"><span class="tech-mark">Py</span>Python</div>
                  <div class="tech-item"><span class="tech-mark">G</span>Groq</div>
                  <div class="tech-item"><span class="tech-mark">LC</span>LangChain</div>
                  <div class="tech-item"><span class="tech-mark">LG</span>LangGraph</div>
                  <div class="tech-item"><span class="tech-mark">F</span>FastAPI</div>
                  <div class="tech-item"><span class="tech-mark">DB</span>SQLite</div>
                  <div class="tech-item"><span class="tech-mark">Ch</span>ChromaDB</div>
                  <div class="tech-item"><span class="tech-mark">HF</span>Hugging Face</div>
                  <div class="tech-item"><span class="tech-mark">M</span>MCP</div>
                  <div class="tech-item"><span class="tech-mark">S</span>Streamlit</div>
                  <div class="tech-item"><span class="tech-mark">R</span>RAG</div>
                </div>
              </div>
            </section>

            <section class="cta-section section-divider" id="assistant">
              <div class="cta-copy">
                <div class="section-kicker">See the experience for yourself</div>
                <h2>Customer support, reimagined.</h2>
                <p>Experience intelligent conversations powered by business data, contextual understanding and automated support workflows.</p>
                <a class="button-primary cta-link" href="?assistant=1#assistant">Start a Conversation {arrow}</a>
              </div>
            </section>
          </main>
          <footer class="site-footer">
            <div><div class="footer-brand"><span class="brand-mark" style="display:inline-grid;vertical-align:middle;margin-right:6px">{sparkle}</span>Demo Store Support</div><div class="footer-description">An AI-powered e-commerce support agent for grounded order, product and policy answers.</div></div>
            <div class="footer-meta">Python · LangGraph · FastAPI · Streamlit<br>Capstone project · Fictional store and simulated refunds</div>
          </footer>
        </div>
        """
    st.markdown(
        "\n".join(line.strip() for line in page.splitlines() if line.strip()),
        unsafe_allow_html=True,
    )
