"""
Finance Credit Follow-Up Email Agent
=====================================
Main Streamlit application entry point.

Architecture:
  - Workflow-based, NOT chatbot-based
  - Central process_invoices() called by APScheduler, simulation, and manual trigger
  - Dark finance SaaS UI with color-coded escalation states
  - Full audit trail in SQLite
  - Gemini 1.5 Flash (primary) → Ollama (fallback) → Template (safety net)
"""

import os
import sys
import logging
import pandas as pd
import streamlit as st
from datetime import datetime

# ─── Path Setup ───────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(__file__))

# ─── Environment ──────────────────────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv()

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO")),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/app.log", mode="a", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# ─── Streamlit Page Config (must be first st call) ───────────────────────────
st.set_page_config(
    page_title="FinanceOps · Credit Collections",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={"About": "AI Finance Credit Follow-Up Agent | Powered by Gemini 1.5 Flash + LangChain"},
)

# ─── Imports (after page config) ─────────────────────────────────────────────
from database.db import init_db
from services.invoice_processor import (
    process_invoices, ingest_csv, get_dashboard_data,
    get_invoice_with_latest_reminder, mark_invoice_paid,
    manually_escalate_invoice,
)
from services.simulation_engine import (
    advance_simulated_date, reset_simulated_date, get_simulation_info,
)
from services.audit_logger import get_recent_logs
from ui.dashboard import (
    inject_css, render_page_header, render_kpi_cards,
    render_email_preview_panel, render_audit_log_feed, render_sidebar_controls,
)
from ui.charts import render_status_pie_chart, render_escalation_bar_chart, render_outstanding_trend_chart
from ui.tables import render_operations_table
from scheduler.jobs import start_scheduler

# ─── Ensure logs dir exists ───────────────────────────────────────────────────
os.makedirs("logs", exist_ok=True)


# ─── App Initialization (runs once per session) ───────────────────────────────
def _initialize_session():
    """Initialize DB, scheduler, and session state once per session."""
    if st.session_state.get("_initialized"):
        return

    # DB init
    init_db()

    # APScheduler (graceful failure in Streamlit Cloud)
    try:
        start_scheduler()
        st.session_state.scheduler_running = True
    except Exception as e:
        logger.warning(f"Scheduler could not start: {e}")
        st.session_state.scheduler_running = False

    # Session state defaults
    defaults = {
        "_initialized": True,
        "preview_invoice_id": None,
        "log_filter_invoice": "",
        "goto_audit": False,
        "action_paid": None,
        "action_escalate": None,
        "table_page": 1,
        "last_process_result": None,
        "active_tab": "dashboard",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ─── Main App ─────────────────────────────────────────────────────────────────
def main():
    _initialize_session()
    inject_css()

    # ── Sidebar Controls ──────────────────────────────────────────────────
    sim_info = get_simulation_info()
    actions = render_sidebar_controls(sim_info)

    # ── Handle: CSV Upload ────────────────────────────────────────────────
    if actions["csv_file"] is not None:
        try:
            df = pd.read_csv(actions["csv_file"])
            result = ingest_csv(df, triggered_by="user")
            if result["imported"] > 0:
                st.sidebar.success(f"✅ {result['imported']} invoices imported")
            if result["duplicates"] > 0:
                st.sidebar.info(f"ℹ️ {result['duplicates']} duplicates skipped")
            if result["errors"]:
                st.sidebar.warning(f"⚠️ {len(result['errors'])} errors:\n" + "\n".join(result["errors"][:3]))
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"CSV Error: {e}")

    # ── Handle: Advance Simulation ────────────────────────────────────────
    if actions["advance_day"]:
        old_date, new_date = advance_simulated_date(days=1)
        from services.audit_logger import log_simulation_advanced
        log_simulation_advanced(old_date, new_date, triggered_by="user")
        # Auto-process after simulation advance
        result = process_invoices(triggered_by="simulation")
        st.session_state.last_process_result = result
        st.rerun()

    # ── Handle: Reset Simulation ──────────────────────────────────────────
    if actions["reset_sim"]:
        reset_simulated_date()
        st.rerun()

    # ── Handle: Process Now ───────────────────────────────────────────────
    if actions["process_now"]:
        with st.spinner("⚡ Processing invoices..."):
            result = process_invoices(triggered_by="manual")
        st.session_state.last_process_result = result
        st.rerun()

    # ── Handle: Mark Paid ─────────────────────────────────────────────────
    if st.session_state.get("action_paid"):
        mark_invoice_paid(st.session_state.action_paid, triggered_by="user")
        st.session_state.action_paid = None
        st.rerun()

    # ── Handle: Escalate ──────────────────────────────────────────────────
    if st.session_state.get("action_escalate"):
        manually_escalate_invoice(st.session_state.action_escalate, triggered_by="user")
        st.session_state.action_escalate = None
        st.rerun()

    # ── Load dashboard data ───────────────────────────────────────────────
    sim_info = get_simulation_info()
    data = get_dashboard_data()
    invoices = data["invoices"]
    kpis = data["kpis"]

    # ── Page Header ───────────────────────────────────────────────────────
    render_page_header(sim_info)

    # ── Last Process Result Banner ────────────────────────────────────────
    result = st.session_state.last_process_result
    if result:
        if result["processed"] > 0 or result["legal_flagged"] > 0:
            st.success(
                f"✅ Processing complete — {result['processed']} reminders generated, "
                f"{result['escalated']} escalated, {result['legal_flagged']} flagged for legal review."
            )
        else:
            st.info("ℹ️ Processing run: no new reminders needed at this time.")
        st.session_state.last_process_result = None

    # ── KPI Row ───────────────────────────────────────────────────────────
    render_kpi_cards(kpis)

    # ── Empty state handling ──────────────────────────────────────────────
    if not invoices:
        st.markdown("""
        <div style="text-align:center;padding:5rem 2rem;border:2px dashed rgba(59,130,246,0.2);
            border-radius:16px;margin-top:1rem;">
            <div style="font-size:3rem;margin-bottom:1rem;">📂</div>
            <h3 style="color:#e2e8f0;margin-bottom:0.5rem;">No Invoices Loaded</h3>
            <p style="color:#64748b;max-width:420px;margin:0 auto 1.5rem;">
                Upload a CSV file using the sidebar to begin processing invoices,
                or load the sample data below.
            </p>
        </div>
        """, unsafe_allow_html=True)

        # Quick load sample data
        st.markdown("<br>", unsafe_allow_html=True)
        col_center = st.columns([2, 1, 2])[1]
        with col_center:
            if st.button("📥 Load Sample Data", use_container_width=True, type="primary"):
                try:
                    sample_path = os.path.join(os.path.dirname(__file__), "data", "sample_invoices.csv")
                    df = pd.read_csv(sample_path)
                    result = ingest_csv(df, triggered_by="user")
                    st.success(f"✅ Loaded {result['imported']} sample invoices!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error loading sample data: {e}")
        return

    # ── Main Tabs ─────────────────────────────────────────────────────────
    default_tab = 1 if st.session_state.get("goto_audit") else 0
    if st.session_state.get("goto_audit"):
        st.session_state.goto_audit = False

    tab_dashboard, tab_audit = st.tabs(["📊 Operations Dashboard", "🔍 Audit Log"])

    # ════════════════════════════════════════════════════════════════════
    # TAB 1: OPERATIONS DASHBOARD
    # ════════════════════════════════════════════════════════════════════
    with tab_dashboard:

        # ── Charts Row ────────────────────────────────────────────────
        chart_left, chart_right = st.columns(2)
        with chart_left:
            st.markdown(
                '<div class="finance-card" style="padding:0.8rem;">',
                unsafe_allow_html=True,
            )
            render_status_pie_chart(kpis)
            st.markdown('</div>', unsafe_allow_html=True)

        with chart_right:
            st.markdown(
                '<div class="finance-card" style="padding:0.8rem;">',
                unsafe_allow_html=True,
            )
            render_escalation_bar_chart(invoices)
            st.markdown('</div>', unsafe_allow_html=True)

        # Outstanding by stage
        render_outstanding_trend_chart(invoices)

        # ── Section: Operations Table ─────────────────────────────────
        st.markdown("""
        <div style="display:flex;align-items:center;justify-content:space-between;
            margin:1.2rem 0 0.8rem;">
            <div>
                <h3 style="margin:0;color:#e2e8f0;font-size:1rem;font-weight:700;">
                    📋 Finance Operations — Invoice Register
                </h3>
                <p style="margin:4px 0 0;color:#64748b;font-size:12px;">
                    Review, filter, preview, and action all active invoices
                </p>
            </div>
        </div>
        """, unsafe_allow_html=True)

        render_operations_table(invoices)

        # ── Email Preview Panel ───────────────────────────────────────
        preview_id = st.session_state.get("preview_invoice_id")
        if preview_id:
            st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
            st.markdown("""
            <h3 style="color:#e2e8f0;font-size:1rem;font-weight:700;margin-bottom:0.8rem;">
                📧 Email Preview — Enterprise Approval Workflow
            </h3>
            """, unsafe_allow_html=True)

            with st.spinner("Loading email preview..."):
                preview_data = get_invoice_with_latest_reminder(preview_id)

            render_email_preview_panel(preview_data)

            if st.button("✕ Close Preview", key="close_preview"):
                st.session_state.preview_invoice_id = None
                st.rerun()

    # ════════════════════════════════════════════════════════════════════
    # TAB 2: AUDIT LOG
    # ════════════════════════════════════════════════════════════════════
    with tab_audit:
        st.markdown("""
        <h3 style="color:#e2e8f0;font-size:1rem;font-weight:700;margin-bottom:1rem;">
            🔍 Audit Trail — System Activity Log
        </h3>
        """, unsafe_allow_html=True)

        # Filters
        af1, af2, af3 = st.columns([3, 2, 2])
        with af1:
            invoice_filter = st.text_input(
                "Filter by invoice",
                value=st.session_state.get("log_filter_invoice", ""),
                placeholder="Invoice # or SYSTEM...",
                key="audit_inv_filter",
                label_visibility="collapsed",
            )
        with af2:
            event_filter = st.selectbox(
                "Event type",
                ["All Events", "Reminder Generated", "Stage Escalated", "Email Approved",
                 "Legal Escalation Flagged", "CSV Imported", "Simulation Advanced",
                 "Processing Completed", "Invoice Marked Paid"],
                key="audit_event_filter",
                label_visibility="collapsed",
            )
        with af3:
            log_limit = st.selectbox(
                "Limit",
                [50, 100, 200, 500],
                key="audit_limit",
                label_visibility="collapsed",
            )

        # Fetch and filter logs
        raw_logs = get_recent_logs(limit=log_limit)

        if invoice_filter.strip():
            raw_logs = [l for l in raw_logs if invoice_filter.lower() in l["invoice_no"].lower()]
        if event_filter != "All Events":
            raw_logs = [l for l in raw_logs if l["event_type"] == event_filter]

        # Summary counts
        event_counts = {}
        for log in raw_logs:
            event_counts[log["event_type"]] = event_counts.get(log["event_type"], 0) + 1

        col_stats = st.columns(min(len(event_counts), 5) or 1)
        for i, (evt, cnt) in enumerate(list(event_counts.items())[:5]):
            with col_stats[i]:
                st.metric(evt[:20], cnt)

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Render log feed
        render_audit_log_feed(raw_logs)

        # Clear filter button
        if st.session_state.get("log_filter_invoice"):
            if st.button("Clear invoice filter"):
                st.session_state.log_filter_invoice = ""
                st.rerun()


# ─── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    main()
