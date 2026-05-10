"""
Dashboard UI — KPI cards, email preview panel, and CSS injection.
"""

import streamlit as st
from typing import Optional


# ─── Master CSS Injection ─────────────────────────────────────────────────────
MASTER_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

/* ── Root ─────────────────────────────────────────────── */
:root {
    --bg:        #060d1f;
    --bg2:       #0d1629;
    --card:      #0f1e38;
    --border:    rgba(59,130,246,0.18);
    --blue:      #3b82f6;
    --cyan:      #06b6d4;
    --green:     #10b981;
    --amber:     #f59e0b;
    --orange:    #f97316;
    --red:       #ef4444;
    --legal:     #7f1d1d;
    --text:      #e2e8f0;
    --muted:     #94a3b8;
    --faint:     #475569;
}

/* ── Global ───────────────────────────────────────────── */
html, body, [class*="css"] { font-family: 'Inter', system-ui, sans-serif !important; }
.stApp { background: linear-gradient(160deg, #060d1f 0%, #0a1628 60%, #060e20 100%) !important; }
#MainMenu, footer, header { visibility: hidden; }
.stDeployButton { display: none; }

/* ── Block container ──────────────────────────────────── */
.main .block-container { padding: 1.2rem 2rem 2rem; max-width: 1700px; }

/* ── Sidebar ──────────────────────────────────────────── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0a1220 0%, #060d1f 100%) !important;
    border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] .block-container { padding: 1.5rem 1rem; }

/* ── Tabs ─────────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    background: rgba(15,30,56,0.5);
    border-radius: 10px;
    padding: 4px;
    border: 1px solid var(--border);
    gap: 4px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px !important;
    color: var(--muted) !important;
    font-weight: 500 !important;
    padding: 8px 20px !important;
    transition: all 0.2s;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, #1d4ed8, #1e40af) !important;
    color: white !important;
    box-shadow: 0 2px 12px rgba(59,130,246,0.3);
}

/* ── Buttons ──────────────────────────────────────────── */
.stButton > button {
    border-radius: 8px !important;
    font-weight: 500 !important;
    font-size: 12px !important;
    transition: all 0.2s ease !important;
    border: 1px solid rgba(59,130,246,0.3) !important;
    background: rgba(30,58,138,0.25) !important;
    color: #93c5fd !important;
}
.stButton > button:hover {
    background: rgba(59,130,246,0.25) !important;
    border-color: rgba(59,130,246,0.6) !important;
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(59,130,246,0.2);
}

/* ── Inputs / Selects ─────────────────────────────────── */
.stTextInput > div > div > input,
.stSelectbox > div > div {
    background: rgba(15,30,56,0.8) !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    color: var(--text) !important;
    font-size: 13px !important;
}

/* ── Metric cards ─────────────────────────────────────── */
[data-testid="stMetric"] {
    background: linear-gradient(135deg, rgba(15,30,56,0.9), rgba(10,20,40,0.9)) !important;
    border: 1px solid var(--border) !important;
    border-radius: 14px !important;
    padding: 1.2rem 1.4rem !important;
    position: relative;
    overflow: hidden;
    transition: transform 0.2s, box-shadow 0.2s;
}
[data-testid="stMetric"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 24px rgba(59,130,246,0.15);
}
[data-testid="stMetricValue"] { color: #f1f5f9 !important; font-size: 1.9rem !important; font-weight: 700 !important; }
[data-testid="stMetricLabel"] { color: var(--muted) !important; font-size: 0.75rem !important;
    text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600; }
[data-testid="stMetricDelta"] { font-size: 0.8rem !important; }

/* ── Expander ─────────────────────────────────────────── */
.streamlit-expanderHeader {
    background: rgba(15,30,56,0.6) !important;
    border-radius: 10px !important;
    border: 1px solid var(--border) !important;
    color: var(--text) !important;
    font-weight: 600 !important;
}
.streamlit-expanderContent {
    background: rgba(8,16,35,0.8) !important;
    border: 1px solid var(--border) !important;
    border-top: none;
    border-radius: 0 0 10px 10px !important;
}

/* ── File uploader ────────────────────────────────────── */
[data-testid="stFileUploader"] {
    background: rgba(15,30,56,0.5) !important;
    border: 2px dashed rgba(59,130,246,0.3) !important;
    border-radius: 12px !important;
    padding: 0.5rem !important;
}

/* ── Info / Success / Warning boxes ──────────────────── */
.stAlert { border-radius: 10px !important; }

/* ── Scrollbar ────────────────────────────────────────── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #060d1f; }
::-webkit-scrollbar-thumb { background: #1e3a5f; border-radius: 3px; }

/* ── Section divider ──────────────────────────────────── */
.section-divider {
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(59,130,246,0.3), transparent);
    margin: 1.5rem 0;
}

/* ── Card wrapper ─────────────────────────────────────── */
.finance-card {
    background: linear-gradient(135deg, rgba(15,30,56,0.85), rgba(8,16,35,0.85));
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.4rem;
    margin-bottom: 1rem;
}
</style>
"""


def inject_css() -> None:
    """Inject the master CSS into the Streamlit page."""
    st.markdown(MASTER_CSS, unsafe_allow_html=True)


def render_page_header(sim_info: dict) -> None:
    """Top-of-page header with branding and simulation status."""
    sim_date = sim_info["current_date"]
    is_sim = sim_info["is_simulating"]
    days_adv = sim_info["days_advanced"]

    sim_badge = ""
    if is_sim:
        sim_badge = (f'<span style="background:rgba(245,158,11,0.15);color:#f59e0b;'
                     f'border:1px solid rgba(245,158,11,0.4);padding:3px 12px;'
                     f'border-radius:20px;font-size:11px;font-weight:600;margin-left:12px;">'
                     f'🕐 SIM +{days_adv}d</span>')

    st.markdown(f"""
    <div style="display:flex;align-items:center;justify-content:space-between;
        padding:0.6rem 0 1.2rem;border-bottom:1px solid rgba(59,130,246,0.15);margin-bottom:1.5rem;">
        <div style="display:flex;align-items:center;gap:14px;">
            <div style="width:42px;height:42px;background:linear-gradient(135deg,#1d4ed8,#0891b2);
                border-radius:10px;display:flex;align-items:center;justify-content:center;
                font-size:20px;box-shadow:0 4px 12px rgba(59,130,246,0.3);">💳</div>
            <div>
                <h1 style="margin:0;font-size:1.35rem;font-weight:800;
                    background:linear-gradient(135deg,#93c5fd,#67e8f9);
                    -webkit-background-clip:text;-webkit-text-fill-color:transparent;">
                    FinanceOps · Credit Collections
                </h1>
                <p style="margin:0;color:#64748b;font-size:12px;font-weight:500;">
                    AI-Assisted Accounts Receivable Platform
                </p>
            </div>
        </div>
        <div style="text-align:right;">
            <div style="color:#94a3b8;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;">
                Active Date
            </div>
            <div style="color:#e2e8f0;font-size:1.1rem;font-weight:700;margin-top:2px;">
                📅 {sim_date}{sim_badge}
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_kpi_cards(kpis: dict) -> None:
    """5-column KPI card row — readable at a glance within 5 seconds."""
    c1, c2, c3, c4, c5 = st.columns(5)

    outstanding = kpis["total_outstanding"]
    outstanding_fmt = f"${outstanding/1_000_000:.1f}M" if outstanding >= 1_000_000 else f"${outstanding/1_000:.0f}K"

    with c1:
        st.metric("🏢 Total Clients", kpis["total_clients"])
    with c2:
        st.metric("🔵 Pending", kpis["pending"],
                  delta=f"{kpis['pending']} need follow-up" if kpis["pending"] else None,
                  delta_color="inverse")
    with c3:
        st.metric("✅ Paid", kpis["paid"],
                  delta="cleared" if kpis["paid"] > 0 else None)
    with c4:
        st.metric("⚡ Escalated", kpis["escalated"] + kpis["legal"],
                  delta=f"⚠ {kpis['legal']} legal" if kpis["legal"] else None,
                  delta_color="inverse")
    with c5:
        st.metric("💰 Outstanding", outstanding_fmt)

    # Accent line under KPIs
    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)


def render_email_preview_panel(data: dict) -> None:
    """Full enterprise-style email preview panel."""
    if not data:
        st.warning("No data found for this invoice.")
        return

    inv = data["invoice"]
    rem = data.get("reminder")
    esc = data["escalation"]

    # Header
    stage_color = esc["color"]
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,rgba(15,30,56,0.95),rgba(8,16,35,0.95));
        border:1px solid {stage_color}44;border-radius:14px;padding:1.4rem;margin-bottom:1rem;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;">
            <div>
                <div style="font-size:11px;color:#64748b;text-transform:uppercase;
                    letter-spacing:0.1em;font-weight:600;margin-bottom:4px;">Email Preview</div>
                <h3 style="margin:0;color:#e2e8f0;font-size:1.1rem;font-weight:700;">
                    {inv['invoice_no']} — {inv['client_name']}
                </h3>
            </div>
            <span style="background:{stage_color}20;color:{stage_color};border:1px solid {stage_color}50;
                padding:4px 14px;border-radius:20px;font-size:12px;font-weight:700;">
                {esc['label']}
            </span>
        </div>
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:1rem;margin-top:1rem;">
            <div><div style="color:#64748b;font-size:10px;text-transform:uppercase;">Amount</div>
                 <div style="color:#34d399;font-weight:700;font-size:1rem;">${inv['amount']:,.2f}</div></div>
            <div><div style="color:#64748b;font-size:10px;text-transform:uppercase;">Due Date</div>
                 <div style="color:#e2e8f0;font-weight:600;">{inv['due_date']}</div></div>
            <div><div style="color:#64748b;font-size:10px;text-transform:uppercase;">Days Overdue</div>
                 <div style="color:{'#ef4444' if inv['days_overdue']>21 else '#f59e0b' if inv['days_overdue']>7 else '#10b981'};
                     font-weight:700;">{inv['days_overdue']} days</div></div>
            <div><div style="color:#64748b;font-size:10px;text-transform:uppercase;">Reminders Sent</div>
                 <div style="color:#e2e8f0;font-weight:600;">{inv['reminder_count']}</div></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if not rem:
        st.info("💡 No email generated yet. Click **⚡ Process Now** to generate reminders.")
        return

    # Email content
    provider_badge = {
        "gemini": ("🤖 Gemini 1.5 Flash", "#3b82f6"),
        "ollama": ("🦙 Ollama (fallback)", "#f59e0b"),
        "template": ("📄 Template (fallback)", "#64748b"),
    }.get(rem.get("llm_provider", ""), ("AI", "#64748b"))

    st.markdown(f"""
    <div style="background:rgba(8,16,35,0.9);border:1px solid rgba(59,130,246,0.2);
        border-radius:14px;padding:1.4rem;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:1rem;">
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:0.1em;font-weight:600;">
                Generated Email
            </div>
            <div style="display:flex;gap:8px;align-items:center;">
                <span style="background:{provider_badge[1]}18;color:{provider_badge[1]};
                    border:1px solid {provider_badge[1]}40;padding:2px 10px;border-radius:20px;font-size:10px;font-weight:600;">
                    {provider_badge[0]}
                </span>
                <span style="background:rgba(16,185,129,0.12);color:#10b981;
                    border:1px solid rgba(16,185,129,0.3);padding:2px 10px;border-radius:20px;font-size:10px;font-weight:600;">
                    {rem.get('send_status','—')}
                </span>
            </div>
        </div>

        <div style="margin-bottom:0.8rem;">
            <div style="color:#64748b;font-size:10px;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:4px;">Subject</div>
            <div style="background:rgba(59,130,246,0.08);border:1px solid rgba(59,130,246,0.2);
                border-radius:8px;padding:10px 14px;color:#93c5fd;font-weight:600;font-size:13px;">
                {rem.get('subject','—')}
            </div>
        </div>

        <div style="margin-bottom:0.8rem;">
            <div style="color:#64748b;font-size:10px;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:4px;">Tone</div>
            <div style="color:#e2e8f0;font-size:12px;font-weight:500;">{rem.get('tone','—')}</div>
        </div>

        <div>
            <div style="color:#64748b;font-size:10px;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:6px;">Email Body</div>
            <div style="background:rgba(15,25,50,0.8);border:1px solid rgba(59,130,246,0.12);
                border-radius:10px;padding:1.2rem;color:#cbd5e1;font-size:13px;line-height:1.75;
                white-space:pre-wrap;font-family:'Inter',system-ui;">
{rem.get('body','—')}
            </div>
        </div>

        <div style="margin-top:1rem;color:#475569;font-size:11px;">
            Generated: {rem.get('generated_at','—')} &nbsp;·&nbsp;
            Key message: {esc.get('key_message','—')} &nbsp;·&nbsp;
            CTA: {esc.get('cta','—')}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Approval buttons
    st.markdown("<br>", unsafe_allow_html=True)
    ab1, ab2, _ = st.columns([1, 1, 3])
    with ab1:
        if st.button("✅ Approve Email", key=f"approve_{inv['id']}", type="primary"):
            from services.audit_logger import log_email_approved
            log_email_approved(inv["invoice_no"], inv["id"], rem.get("stage", 0))
            st.success("Email approved and logged.")
    with ab2:
        if st.button("❌ Reject", key=f"reject_{inv['id']}"):
            st.warning("Email rejected. No action taken.")


def render_audit_log_feed(logs: list, invoice_filter: str = "") -> None:
    """Chronological audit activity feed."""
    if not logs:
        st.markdown(
            '<div style="text-align:center;padding:3rem;color:#475569;">'
            '<div style="font-size:2rem">📭</div>'
            '<div>No audit events found</div></div>',
            unsafe_allow_html=True,
        )
        return

    event_icons = {
        "Reminder Generated":      ("📧", "#3b82f6"),
        "Stage Escalated":         ("⚡", "#f59e0b"),
        "Email Approved":          ("✅", "#10b981"),
        "Email Rejected":          ("❌", "#ef4444"),
        "Legal Escalation Flagged": ("⚠️", "#7f1d1d"),
        "CSV Imported":            ("📥", "#06b6d4"),
        "Simulation Advanced":     ("⏩", "#8b5cf6"),
        "Manual Escalation":       ("🔴", "#f97316"),
        "Invoice Marked Paid":     ("💚", "#10b981"),
        "Dry Run Completed":       ("🧪", "#64748b"),
        "Processing Started":      ("▶️", "#3b82f6"),
        "Processing Completed":    ("🏁", "#10b981"),
    }

    for log in logs:
        icon, color = event_icons.get(log["event_type"], ("•", "#64748b"))
        ts = str(log["timestamp"])[:19] if log["timestamp"] else "—"
        stage_txt = f" · Stage {log['stage']}" if log.get("stage") else ""
        amount_txt = f" · ${log['amount']:,.0f}" if log.get("amount") else ""

        st.markdown(f"""
        <div style="display:flex;gap:14px;padding:12px 16px;margin-bottom:6px;
            background:rgba(15,25,50,0.6);border:1px solid rgba(59,130,246,0.1);
            border-left:3px solid {color};border-radius:0 8px 8px 0;
            align-items:flex-start;transition:background 0.2s;">
            <div style="font-size:1.2rem;margin-top:2px;">{icon}</div>
            <div style="flex:1;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <span style="color:{color};font-weight:700;font-size:12px;">{log['event_type']}</span>
                    <span style="color:#475569;font-size:10px;font-family:monospace;">{ts}</span>
                </div>
                <div style="color:#94a3b8;font-size:12px;margin-top:3px;">{log['event_description']}</div>
                <div style="color:#475569;font-size:10px;margin-top:4px;">
                    <span style="background:rgba(59,130,246,0.1);color:#60a5fa;padding:1px 8px;
                        border-radius:10px;margin-right:6px;">{log['invoice_no']}</span>
                    {f'<span style="color:#64748b;">{log["triggered_by"]}</span>' if log.get('triggered_by') else ''}
                    {stage_txt}{amount_txt}
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)


def render_sidebar_controls(sim_info: dict) -> dict:
    """Sidebar: CSV upload, simulation control, processing triggers."""
    st.sidebar.markdown("""
    <div style="padding:0.5rem 0 1rem;">
        <div style="font-size:10px;color:#475569;text-transform:uppercase;letter-spacing:0.12em;
            font-weight:700;margin-bottom:8px;">Navigation</div>
    </div>
    """, unsafe_allow_html=True)

    actions = {
        "csv_file": None,
        "process_now": False,
        "advance_day": False,
        "reset_sim": False,
        "mark_paid_id": None,
    }

    # ── CSV Upload ────────────────────────────────────────────────────────
    st.sidebar.markdown(
        '<div style="font-size:10px;color:#475569;text-transform:uppercase;'
        'letter-spacing:0.1em;font-weight:700;margin-bottom:6px;">📤 Data Ingestion</div>',
        unsafe_allow_html=True,
    )
    uploaded = st.sidebar.file_uploader(
        "Upload Invoice CSV",
        type=["csv"],
        help="CSV must include: invoice_no, client, amount, due_date",
        label_visibility="collapsed",
    )
    actions["csv_file"] = uploaded

    st.sidebar.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # ── Simulation Clock ──────────────────────────────────────────────────
    sim_date = sim_info["current_date"]
    days_adv = sim_info["days_advanced"]
    is_sim = sim_info["is_simulating"]

    st.sidebar.markdown(
        '<div style="font-size:10px;color:#475569;text-transform:uppercase;'
        'letter-spacing:0.1em;font-weight:700;margin-bottom:8px;">⏱ Simulation Clock</div>',
        unsafe_allow_html=True,
    )

    sim_color = "#f59e0b" if is_sim else "#10b981"
    st.sidebar.markdown(f"""
    <div style="background:rgba(15,25,50,0.7);border:1px solid {sim_color}40;
        border-radius:10px;padding:12px;margin-bottom:10px;text-align:center;">
        <div style="font-size:10px;color:#64748b;text-transform:uppercase;letter-spacing:0.08em;">
            {'🕐 Simulated' if is_sim else '📅 Real'} Date
        </div>
        <div style="font-size:1.2rem;font-weight:800;color:{sim_color};margin-top:4px;">
            {sim_date}
        </div>
        {'<div style="font-size:10px;color:#f59e0b;margin-top:2px;">+' + str(days_adv) + ' days simulated</div>' if is_sim else ''}
    </div>
    """, unsafe_allow_html=True)

    if st.sidebar.button("⏩ +1 Day", use_container_width=True, help="Advance simulation by 1 day"):
        actions["advance_day"] = True

    if is_sim:
        if st.sidebar.button("↺ Reset to Today", use_container_width=True):
            actions["reset_sim"] = True

    st.sidebar.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # ── Processing ────────────────────────────────────────────────────────
    st.sidebar.markdown(
        '<div style="font-size:10px;color:#475569;text-transform:uppercase;'
        'letter-spacing:0.1em;font-weight:700;margin-bottom:8px;">⚡ Processing</div>',
        unsafe_allow_html=True,
    )
    if st.sidebar.button("🔄 Process Now", use_container_width=True,
                         help="Run process_invoices() manually"):
        actions["process_now"] = True

    # ── Info footer ───────────────────────────────────────────────────────
    st.sidebar.markdown("<br><br>", unsafe_allow_html=True)
    st.sidebar.markdown("""
    <div style="font-size:10px;color:#334155;text-align:center;line-height:1.6;">
        <div style="color:#475569;margin-bottom:4px;font-weight:600;">Finance Credit Agent</div>
        Gemini 1.5 Flash · LangChain<br>
        SQLite · APScheduler<br>
        <span style="color:#1d4ed8;">Dry Run Mode Active</span>
    </div>
    """, unsafe_allow_html=True)

    return actions
