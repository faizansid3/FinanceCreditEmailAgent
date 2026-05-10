"""
Plotly chart components for the Finance Dashboard.
Dark-themed, interactive, finance-grade visualizations.
"""

import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

# ─── Shared Chart Config ──────────────────────────────────────────────────────
CHART_BG = "rgba(0,0,0,0)"
PAPER_BG = "rgba(0,0,0,0)"
FONT_FAMILY = "Inter, system-ui, sans-serif"
FONT_COLOR = "#e2e8f0"
GRID_COLOR = "rgba(255,255,255,0.06)"

STAGE_COLORS = {
    "Not Due": "#64748b",
    "Stage 1": "#10b981",
    "Stage 2": "#f59e0b",
    "Stage 3": "#f97316",
    "Stage 4": "#ef4444",
    "Legal": "#7f1d1d",
}

STATUS_COLORS = {
    "Paid": "#10b981",
    "Pending": "#3b82f6",
    "Escalated": "#f97316",
    "Legal": "#7f1d1d",
}


def _base_layout(**kwargs) -> dict:
    """Shared Plotly layout defaults for a premium dark finance look."""
    return dict(
        paper_bgcolor=PAPER_BG,
        plot_bgcolor=CHART_BG,
        font=dict(family=FONT_FAMILY, color=FONT_COLOR, size=12),
        margin=dict(l=16, r=16, t=40, b=16),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.25,
            xanchor="center",
            x=0.5,
            font=dict(size=11, color="#94a3b8"),
            bgcolor="rgba(0,0,0,0)",
        ),
        **kwargs,
    )


def render_status_pie_chart(kpis: dict) -> None:
    """Donut chart — Invoice Status Distribution."""
    labels = ["Pending", "Paid", "Escalated", "Legal"]
    values = [kpis["pending"], kpis["paid"], kpis["escalated"], kpis["legal"]]
    colors = [STATUS_COLORS[l] for l in labels]

    # Filter out zero-value slices for cleanliness
    filtered = [(l, v, c) for l, v, c in zip(labels, values, colors) if v > 0]
    if not filtered:
        st.info("No invoice data to display.")
        return

    f_labels, f_values, f_colors = zip(*filtered)

    fig = go.Figure(go.Pie(
        labels=f_labels,
        values=f_values,
        hole=0.62,
        marker=dict(
            colors=f_colors,
            line=dict(color="#060d1f", width=3),
        ),
        textinfo="percent+label",
        textfont=dict(size=12, color="#e2e8f0"),
        hovertemplate="<b>%{label}</b><br>Count: %{value}<br>Share: %{percent}<extra></extra>",
        pull=[0.04 if l == "Legal" else 0 for l in f_labels],
    ))

    # Center annotation
    total = sum(f_values)
    fig.add_annotation(
        text=f"<b>{total}</b><br><span style='font-size:11px;color:#94a3b8'>Total</span>",
        x=0.5, y=0.5,
        font=dict(size=22, color="#e2e8f0", family=FONT_FAMILY),
        showarrow=False,
        align="center",
    )

    fig.update_layout(
        title=dict(
            text="Invoice Status Distribution",
            font=dict(size=14, color="#94a3b8"),
            x=0.02,
        ),
        **_base_layout(),
        height=320,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def render_escalation_bar_chart(invoices: list) -> None:
    """Horizontal bar chart — Escalation Stage Distribution."""
    stage_counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for inv in invoices:
        stage = inv.get("current_stage", 0)
        stage_counts[stage] = stage_counts.get(stage, 0) + 1

    stage_labels = {
        0: "Not Due",
        1: "Stage 1 — Friendly",
        2: "Stage 2 — Firm",
        3: "Stage 3 — Serious",
        4: "Stage 4 — Urgent",
        5: "⚠ Legal",
    }
    stage_colors_list = ["#64748b", "#10b981", "#f59e0b", "#f97316", "#ef4444", "#7f1d1d"]

    labels = [stage_labels[k] for k in sorted(stage_counts.keys())]
    values = [stage_counts[k] for k in sorted(stage_counts.keys())]
    colors = stage_colors_list

    fig = go.Figure()
    for label, value, color in zip(labels, values, colors):
        if value > 0:
            fig.add_trace(go.Bar(
                name=label,
                x=[label],
                y=[value],
                marker=dict(
                    color=color,
                    opacity=0.9,
                    line=dict(color="rgba(255,255,255,0.1)", width=1),
                ),
                text=[str(value)],
                textposition="outside",
                textfont=dict(color="#e2e8f0", size=13),
                hovertemplate=f"<b>{label}</b><br>Count: %{{y}}<extra></extra>",
            ))

    fig.update_layout(
        title=dict(
            text="Escalation Stage Distribution",
            font=dict(size=14, color="#94a3b8"),
            x=0.02,
        ),
        **_base_layout(showlegend=False),
        height=320,
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            tickfont=dict(size=10, color="#64748b"),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=GRID_COLOR,
            zeroline=False,
            tickfont=dict(size=11, color="#94a3b8"),
        ),
        bargap=0.3,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def render_outstanding_trend_chart(invoices: list) -> None:
    """Bar chart — Outstanding amount by escalation stage."""
    stage_amounts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    stage_labels = {
        1: "Stage 1", 2: "Stage 2", 3: "Stage 3", 4: "Stage 4", 5: "Legal"
    }
    colors = ["#10b981", "#f59e0b", "#f97316", "#ef4444", "#7f1d1d"]

    for inv in invoices:
        stage = inv.get("current_stage", 0)
        if stage in stage_amounts and inv.get("payment_status") != "Paid":
            stage_amounts[stage] += inv.get("amount", 0)

    labels = [stage_labels[k] for k in sorted(stage_amounts.keys()) if stage_amounts[k] > 0]
    values = [stage_amounts[k] for k in sorted(stage_amounts.keys()) if stage_amounts[k] > 0]
    bar_colors = [colors[i] for i, k in enumerate(sorted(stage_amounts.keys())) if stage_amounts[k] > 0]

    if not labels:
        return

    fig = go.Figure(go.Bar(
        x=labels,
        y=values,
        marker=dict(color=bar_colors, opacity=0.85),
        text=[f"${v:,.0f}" for v in values],
        textposition="outside",
        textfont=dict(color="#e2e8f0", size=12),
        hovertemplate="<b>%{x}</b><br>Outstanding: $%{y:,.2f}<extra></extra>",
    ))

    fig.update_layout(
        title=dict(
            text="Outstanding Amount by Stage ($)",
            font=dict(size=14, color="#94a3b8"),
            x=0.02,
        ),
        **_base_layout(showlegend=False),
        height=260,
        xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color="#94a3b8")),
        yaxis=dict(
            showgrid=True, gridcolor=GRID_COLOR, zeroline=False,
            tickprefix="$", tickfont=dict(color="#94a3b8"),
        ),
        bargap=0.3,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
