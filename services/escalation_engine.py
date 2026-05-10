"""
Deterministic Escalation Engine.

Rules are FIXED — AI has no influence on stage assignment.
Only AI email wording is LLM-generated.
"""

from dataclasses import dataclass
from typing import Tuple


# ─── Stage Constants ──────────────────────────────────────────────────────────
STAGE_NOT_DUE = 0
STAGE_1 = 1  # 1–7 days overdue
STAGE_2 = 2  # 8–14 days overdue
STAGE_3 = 3  # 15–21 days overdue
STAGE_4 = 4  # 22–30 days overdue
STAGE_LEGAL = 5  # 30+ days overdue


@dataclass(frozen=True)
class EscalationResult:
    stage: int
    tone: str
    label: str
    color: str
    key_message: str
    cta: str
    requires_manual_review: bool


# ─── Escalation Matrix ────────────────────────────────────────────────────────
ESCALATION_MATRIX = {
    STAGE_NOT_DUE: EscalationResult(
        stage=0,
        tone="N/A",
        label="Not Due",
        color="#64748b",
        key_message="Payment not yet due",
        cta="",
        requires_manual_review=False,
    ),
    STAGE_1: EscalationResult(
        stage=1,
        tone="Warm & Friendly",
        label="Stage 1 — Friendly",
        color="#10b981",
        key_message="Gentle reminder, assume oversight",
        cta="Pay now link / bank details",
        requires_manual_review=False,
    ),
    STAGE_2: EscalationResult(
        stage=2,
        tone="Polite but Firm",
        label="Stage 2 — Firm",
        color="#f59e0b",
        key_message="Payment still pending, request confirmation",
        cta="Confirm payment date",
        requires_manual_review=False,
    ),
    STAGE_3: EscalationResult(
        stage=3,
        tone="Formal & Serious",
        label="Stage 3 — Serious",
        color="#f97316",
        key_message="Escalating concern; mention impact",
        cta="Respond within 48 hours",
        requires_manual_review=False,
    ),
    STAGE_4: EscalationResult(
        stage=4,
        tone="Stern & Urgent",
        label="Stage 4 — Urgent",
        color="#ef4444",
        key_message="Final reminder before escalation",
        cta="Pay immediately or call us",
        requires_manual_review=False,
    ),
    STAGE_LEGAL: EscalationResult(
        stage=5,
        tone="Legal Escalation",
        label="⚠ Legal Escalation",
        color="#7f1d1d",
        key_message="Human review required; mention impact",
        cta="Assign to finance manager",
        requires_manual_review=True,
    ),
}


def compute_stage(days_overdue: int) -> EscalationResult:
    """
    Deterministic escalation stage computation.
    Input: days_overdue (can be negative for future invoices)
    Output: EscalationResult with stage, tone, color, messaging
    """
    if days_overdue <= 0:
        return ESCALATION_MATRIX[STAGE_NOT_DUE]
    elif days_overdue <= 7:
        return ESCALATION_MATRIX[STAGE_1]
    elif days_overdue <= 14:
        return ESCALATION_MATRIX[STAGE_2]
    elif days_overdue <= 21:
        return ESCALATION_MATRIX[STAGE_3]
    elif days_overdue <= 30:
        return ESCALATION_MATRIX[STAGE_4]
    else:
        return ESCALATION_MATRIX[STAGE_LEGAL]


def get_stage_label(stage: int) -> str:
    """Human-readable label for a stage integer."""
    return ESCALATION_MATRIX.get(stage, ESCALATION_MATRIX[0]).label


def get_stage_color(stage: int) -> str:
    """Hex color for a stage integer."""
    return ESCALATION_MATRIX.get(stage, ESCALATION_MATRIX[0]).color


def get_all_stages() -> list:
    """Return all stage results for UI rendering."""
    return list(ESCALATION_MATRIX.values())


def get_payment_status_from_stage(stage: int, current_status: str) -> str:
    """Map escalation stage to payment status string."""
    if current_status == "Paid":
        return "Paid"
    if stage == STAGE_LEGAL:
        return "Legal"
    if stage >= STAGE_3:
        return "Escalated"
    if stage >= STAGE_1:
        return "Pending"
    return current_status
