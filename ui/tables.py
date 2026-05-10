"""
Finance Operations Table — filterable, sortable, paginated invoice grid.
"""

import streamlit as st
from typing import Optional


def _stage_pill(stage: int) -> str:
    styles = {
        0: ("#64748b", "#0f172a", "Not Due"),
        1: ("#10b981", "#052e16", "S1 Friendly"),
        2: ("#f59e0b", "#431407", "S2 Firm"),
        3: ("#f97316", "#431407", "S3 Serious"),
        4: ("#ef4444", "#450a0a", "S4 Urgent"),
        5: ("#ef4444", "#450a0a", "⚠ Legal"),
    }
    fg, bg, label = styles.get(stage, ("#64748b", "#0f172a", "Unknown"))
    return (f'<span style="background:{bg};color:{fg};border:1px solid {fg};'
            f'padding:2px 10px;border-radius:12px;font-size:11px;font-weight:600;">{label}</span>')


def _status_pill(status: str) -> str:
    colors = {
        "Paid": ("#10b981", "#052e16"),
        "Pending": ("#3b82f6", "#0c1a3a"),
        "Escalated": ("#f97316", "#431407"),
        "Legal": ("#ef4444", "#450a0a"),
    }
    fg, bg = colors.get(status, ("#94a3b8", "#1e293b"))
    return (f'<span style="background:{bg};color:{fg};border:1px solid {fg};'
            f'padding:2px 10px;border-radius:12px;font-size:11px;font-weight:600;">{status}</span>')


def render_filter_bar(invoices: list) -> dict:
    col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
    with col1:
        search = st.text_input("🔍", placeholder="Search client or invoice #",
                               key="table_search", label_visibility="collapsed")
    with col2:
        status_filter = st.selectbox("Status", ["All", "Pending", "Paid", "Escalated", "Legal"],
                                     key="table_status", label_visibility="collapsed")
    with col3:
        stage_filter = st.selectbox("Stage", ["All Stages", "Stage 1", "Stage 2", "Stage 3", "Stage 4", "Legal"],
                                    key="table_stage", label_visibility="collapsed")
    with col4:
        overdue_filter = st.selectbox("Overdue", ["All", "1–7 days", "8–14 days", "15–21 days",
                                                   "22–30 days", "30+ days", "High Value (>$10K)"],
                                      key="table_overdue", label_visibility="collapsed")
    return {"search": search.lower().strip(), "status": status_filter,
            "stage": stage_filter, "overdue": overdue_filter}


def _apply_filters(invoices: list, filters: dict) -> list:
    result = invoices[:]
    if filters["search"]:
        q = filters["search"]
        result = [r for r in result if q in r["client_name"].lower() or q in r["invoice_no"].lower()]
    if filters["status"] != "All":
        result = [r for r in result if r["payment_status"] == filters["status"]]
    stage_map = {"Stage 1": 1, "Stage 2": 2, "Stage 3": 3, "Stage 4": 4, "Legal": 5}
    if filters["stage"] != "All Stages":
        t = stage_map.get(filters["stage"])
        if t:
            result = [r for r in result if r["current_stage"] == t]
    ov = filters["overdue"]
    if ov == "1–7 days":
        result = [r for r in result if 1 <= r["days_overdue"] <= 7]
    elif ov == "8–14 days":
        result = [r for r in result if 8 <= r["days_overdue"] <= 14]
    elif ov == "15–21 days":
        result = [r for r in result if 15 <= r["days_overdue"] <= 21]
    elif ov == "22–30 days":
        result = [r for r in result if 22 <= r["days_overdue"] <= 30]
    elif ov == "30+ days":
        result = [r for r in result if r["days_overdue"] > 30]
    elif ov == "High Value (>$10K)":
        result = [r for r in result if r["amount"] > 10000]
    return result


def render_operations_table(invoices: list) -> Optional[int]:
    """Render main invoice table. Returns selected invoice ID or None."""
    filters = render_filter_bar(invoices)
    filtered = _apply_filters(invoices, filters)

    # Sort controls
    sc, sd, cc = st.columns([2, 1, 4])
    with sc:
        sort_by = st.selectbox("Sort by",
            ["days_overdue", "amount", "client_name", "current_stage"],
            format_func=lambda x: {"days_overdue": "📅 Days Overdue", "amount": "💰 Amount",
                                    "client_name": "🏢 Client", "current_stage": "⚡ Stage"}.get(x, x),
            key="table_sort", label_visibility="collapsed")
    with sd:
        sort_desc = st.selectbox("Dir", ["↓ Desc", "↑ Asc"],
                                  key="table_dir", label_visibility="collapsed") == "↓ Desc"
    with cc:
        st.markdown(f'<p style="color:#64748b;font-size:13px;margin-top:8px;">'
                    f'Showing <b style="color:#e2e8f0">{len(filtered)}</b> of '
                    f'<b style="color:#e2e8f0">{len(invoices)}</b> invoices</p>',
                    unsafe_allow_html=True)

    filtered.sort(key=lambda x: (x.get(sort_by) or 0), reverse=sort_desc)

    if not filtered:
        st.markdown('<div style="text-align:center;padding:3rem;color:#475569;">'
                    '<div style="font-size:2.5rem">📭</div>'
                    '<div>No invoices match your filters</div></div>', unsafe_allow_html=True)
        return None

    # Pagination
    PAGE_SIZE = 10
    total_pages = max(1, (len(filtered) + PAGE_SIZE - 1) // PAGE_SIZE)
    if "table_page" not in st.session_state:
        st.session_state.table_page = 1
    st.session_state.table_page = min(st.session_state.table_page, total_pages)
    start = (st.session_state.table_page - 1) * PAGE_SIZE
    page_rows = filtered[start: start + PAGE_SIZE]

    # Column headers
    cols_def = "110px 170px 100px 100px 80px 130px 110px 130px 145px 1fr"
    st.markdown(f"""
    <div style="display:grid;grid-template-columns:{cols_def};gap:0;
        background:rgba(30,58,95,0.5);border:1px solid rgba(59,130,246,0.25);
        border-radius:10px 10px 0 0;padding:10px 14px;">
        {"".join(f'<div style="color:#64748b;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:0.1em;">{h}</div>'
                  for h in ["Invoice #","Client","Amount","Due Date","Overdue","Stage","Status","Tone","Last Reminder","Actions"])}
    </div>""", unsafe_allow_html=True)

    selected_id = None
    for i, row in enumerate(page_rows):
        row_bg = "rgba(15,25,50,0.7)" if i % 2 == 0 else "rgba(8,15,35,0.7)"
        ov = row["days_overdue"]
        ov_color = ("#ef4444" if ov > 21 else "#f97316" if ov > 14 else
                    "#f59e0b" if ov > 7 else "#10b981" if ov > 0 else "#64748b")
        ov_html = (f'<b style="color:{ov_color}">{ov}d</b>' if ov > 0 else
                   '<span style="color:#475569">—</span>')
        tone_short = (row.get("tone", "—") or "—").split("&")[0].strip()

        st.markdown(f"""
        <div style="display:grid;grid-template-columns:{cols_def};gap:0;
            background:{row_bg};border:1px solid rgba(59,130,246,0.08);border-top:none;
            padding:9px 14px;align-items:center;">
            <div style="color:#93c5fd;font-size:11px;font-family:monospace;font-weight:500;">{row['invoice_no']}</div>
            <div style="color:#e2e8f0;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"
                 title="{row['client_name']}">{row['client_name'][:22]}{'…' if len(row['client_name'])>22 else ''}</div>
            <div style="color:#34d399;font-size:13px;font-weight:700;">${row['amount']:,.0f}</div>
            <div style="color:#94a3b8;font-size:11px;">{row['due_date']}</div>
            <div style="font-size:12px;">{ov_html}</div>
            <div>{_stage_pill(row['current_stage'])}</div>
            <div>{_status_pill(row['payment_status'])}</div>
            <div style="color:#94a3b8;font-size:11px;">{tone_short}</div>
            <div style="color:#64748b;font-size:11px;">{row['last_reminder_sent']}</div>
            <div style="color:#475569;font-size:10px;">↓ actions</div>
        </div>""", unsafe_allow_html=True)

        # Action buttons
        a1, a2, a3, a4, _ = st.columns([1, 1, 1, 1, 3])
        with a1:
            if st.button("👁 Preview", key=f"prev_{row['id']}"):
                st.session_state.preview_invoice_id = row["id"]
                selected_id = row["id"]
        with a2:
            if st.button("📋 Logs", key=f"log_{row['id']}"):
                st.session_state.log_filter_invoice = row["invoice_no"]
                st.session_state.goto_audit = True
        with a3:
            if row["payment_status"] != "Paid":
                if st.button("✅ Paid", key=f"paid_{row['id']}"):
                    st.session_state.action_paid = row["id"]
        with a4:
            if row["payment_status"] not in ["Paid", "Legal"]:
                if st.button("⚡ Escalate", key=f"esc_{row['id']}"):
                    st.session_state.action_escalate = row["id"]

    # Pagination
    if total_pages > 1:
        st.markdown("<br>", unsafe_allow_html=True)
        _, p1, p2, p3, _ = st.columns([3, 1, 1, 1, 3])
        with p1:
            if st.button("← Prev", disabled=st.session_state.table_page <= 1, key="pg_prev"):
                st.session_state.table_page -= 1
                st.rerun()
        with p2:
            st.markdown(f'<div style="text-align:center;color:#94a3b8;padding-top:6px;">'
                        f'{st.session_state.table_page}/{total_pages}</div>', unsafe_allow_html=True)
        with p3:
            if st.button("Next →", disabled=st.session_state.table_page >= total_pages, key="pg_next"):
                st.session_state.table_page += 1
                st.rerun()

    return selected_id
