"""
Audit Logger — immutable event trail for all system actions.
Every reminder, escalation, approval, and simulation step is logged.
"""

import logging
from datetime import datetime
from typing import Optional

from database.db import get_db
from database.models import AuditLog

logger = logging.getLogger(__name__)

# ─── Event Type Constants ─────────────────────────────────────────────────────
EVENT_REMINDER_GENERATED = "Reminder Generated"
EVENT_STAGE_ESCALATED = "Stage Escalated"
EVENT_EMAIL_APPROVED = "Email Approved"
EVENT_EMAIL_REJECTED = "Email Rejected"
EVENT_DRY_RUN = "Dry Run Completed"
EVENT_LEGAL_FLAGGED = "Legal Escalation Flagged"
EVENT_CSV_IMPORTED = "CSV Imported"
EVENT_SIMULATION_ADVANCED = "Simulation Advanced"
EVENT_MANUAL_ESCALATE = "Manual Escalation"
EVENT_INVOICE_PAID = "Invoice Marked Paid"
EVENT_PROCESSING_STARTED = "Processing Started"
EVENT_PROCESSING_COMPLETED = "Processing Completed"


def log_event(
    invoice_no: str,
    event_type: str,
    event_description: str,
    invoice_id: Optional[int] = None,
    tone: Optional[str] = None,
    send_status: Optional[str] = None,
    triggered_by: str = "system",
    stage: Optional[int] = None,
    amount: Optional[float] = None,
) -> Optional[AuditLog]:
    """
    Persist an audit event to SQLite.
    Returns the created AuditLog or None on failure.
    """
    try:
        with get_db() as db:
            log = AuditLog(
                invoice_id=invoice_id,
                invoice_no=invoice_no,
                event_type=event_type,
                event_description=event_description,
                tone=tone,
                send_status=send_status,
                triggered_by=triggered_by,
                stage=stage,
                amount=amount,
                timestamp=datetime.utcnow(),
            )
            db.add(log)
            db.flush()
            log_id = log.id
            logger.info(f"[AUDIT] {event_type} | {invoice_no} | {triggered_by}")
            return log
    except Exception as e:
        logger.error(f"Failed to write audit log: {e}")
        return None


def log_reminder_generated(
    invoice_no: str,
    invoice_id: int,
    stage: int,
    tone: str,
    amount: float,
    triggered_by: str = "system",
) -> None:
    log_event(
        invoice_no=invoice_no,
        invoice_id=invoice_id,
        event_type=EVENT_REMINDER_GENERATED,
        event_description=f"Stage {stage} reminder generated. Tone: {tone}. Amount: ${amount:,.2f}.",
        tone=tone,
        send_status="Dry Run Success",
        triggered_by=triggered_by,
        stage=stage,
        amount=amount,
    )


def log_stage_escalated(
    invoice_no: str,
    invoice_id: int,
    old_stage: int,
    new_stage: int,
    triggered_by: str = "system",
) -> None:
    log_event(
        invoice_no=invoice_no,
        invoice_id=invoice_id,
        event_type=EVENT_STAGE_ESCALATED,
        event_description=f"Stage escalated from {old_stage} → {new_stage}.",
        triggered_by=triggered_by,
        stage=new_stage,
    )


def log_legal_flagged(
    invoice_no: str,
    invoice_id: int,
    amount: float,
    days_overdue: int,
    triggered_by: str = "system",
) -> None:
    log_event(
        invoice_no=invoice_no,
        invoice_id=invoice_id,
        event_type=EVENT_LEGAL_FLAGGED,
        event_description=(
            f"Invoice flagged for legal/finance review. "
            f"{days_overdue} days overdue. Amount: ${amount:,.2f}. "
            f"No automated email sent — manual review required."
        ),
        stage=5,
        amount=amount,
        triggered_by=triggered_by,
    )


def log_csv_import(count: int, duplicates: int, triggered_by: str = "user") -> None:
    log_event(
        invoice_no="BATCH",
        event_type=EVENT_CSV_IMPORTED,
        event_description=f"CSV imported: {count} invoices loaded, {duplicates} duplicates skipped.",
        triggered_by=triggered_by,
    )


def log_simulation_advanced(old_date, new_date, triggered_by: str = "user") -> None:
    log_event(
        invoice_no="SYSTEM",
        event_type=EVENT_SIMULATION_ADVANCED,
        event_description=f"Simulated date advanced from {old_date} → {new_date}.",
        triggered_by=triggered_by,
    )


def log_email_approved(
    invoice_no: str,
    invoice_id: int,
    stage: int,
    approved_by: str = "user",
) -> None:
    log_event(
        invoice_no=invoice_no,
        invoice_id=invoice_id,
        event_type=EVENT_EMAIL_APPROVED,
        event_description=f"Stage {stage} email approved for sending.",
        send_status="Approved",
        triggered_by=approved_by,
        stage=stage,
    )


def log_manual_escalation(
    invoice_no: str,
    invoice_id: int,
    new_stage: int,
    triggered_by: str = "user",
) -> None:
    log_event(
        invoice_no=invoice_no,
        invoice_id=invoice_id,
        event_type=EVENT_MANUAL_ESCALATE,
        event_description=f"Manually escalated to Stage {new_stage} by {triggered_by}.",
        stage=new_stage,
        triggered_by=triggered_by,
    )


def get_recent_logs(limit: int = 100, invoice_no: Optional[str] = None):
    """Fetch recent audit logs, optionally filtered by invoice."""
    from database.models import AuditLog
    with get_db() as db:
        q = db.query(AuditLog)
        if invoice_no:
            q = q.filter(AuditLog.invoice_no == invoice_no)
        logs = q.order_by(AuditLog.timestamp.desc()).limit(limit).all()
        # Detach from session
        result = []
        for log in logs:
            result.append({
                "id": log.id,
                "invoice_no": log.invoice_no,
                "event_type": log.event_type,
                "event_description": log.event_description,
                "tone": log.tone,
                "send_status": log.send_status,
                "triggered_by": log.triggered_by,
                "stage": log.stage,
                "amount": log.amount,
                "timestamp": log.timestamp,
            })
        return result
