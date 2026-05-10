"""
Invoice Processor — Central Workflow Engine.

THE SINGLE process_invoices() function called by:
  1. APScheduler (daily 9AM)
  2. +1 Day simulation button
  3. Manual refresh trigger

All business logic lives here — zero duplication.
"""

import logging
import re
from datetime import datetime, date
from typing import Optional

import pandas as pd

from database.db import get_db
from database.models import Invoice, Reminder, AuditLog
from services.escalation_engine import compute_stage, get_payment_status_from_stage
from services.email_generator import generate_email
from services.audit_logger import (
    log_reminder_generated,
    log_stage_escalated,
    log_legal_flagged,
    log_csv_import,
    log_event,
    EVENT_PROCESSING_STARTED,
    EVENT_PROCESSING_COMPLETED,
    EVENT_INVOICE_PAID,
)
from services.simulation_engine import get_simulated_date

logger = logging.getLogger(__name__)

# ─── Required CSV columns ─────────────────────────────────────────────────────
REQUIRED_COLUMNS = {"invoice_no", "client", "amount", "due_date"}
OPTIONAL_COLUMNS = {"email", "payment_status", "notes"}


def _clean_email(email_val) -> Optional[str]:
    """Validate and clean an email address."""
    if not email_val or pd.isna(email_val):
        return None
    email_str = str(email_val).strip()
    pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
    return email_str if re.match(pattern, email_str) else None


def _reminder_sent_today_for_stage(db, invoice_id: int, stage: int, today: date) -> bool:
    """Check if a reminder for this stage was already sent today (idempotency guard)."""
    reminder = db.query(Reminder).filter(
        Reminder.invoice_id == invoice_id,
        Reminder.stage == stage,
        Reminder.generated_at >= datetime.combine(today, datetime.min.time()),
    ).first()
    return reminder is not None


# ─── CSV Ingestion ────────────────────────────────────────────────────────────

def ingest_csv(df: pd.DataFrame, triggered_by: str = "user") -> dict:
    """
    Import invoices from a validated DataFrame into SQLite.
    CSV is ingestion-only — never modified after import.
    
    Returns: summary dict with counts
    """
    results = {"imported": 0, "duplicates": 0, "errors": [], "skipped": 0}

    # Normalize column names
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    # Validate required columns
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"CSV missing required columns: {missing}")

    # Remove completely empty rows
    df = df.dropna(subset=["invoice_no", "amount", "due_date"])

    with get_db() as db:
        for idx, row in df.iterrows():
            try:
                invoice_no = str(row["invoice_no"]).strip()
                if not invoice_no:
                    results["skipped"] += 1
                    continue

                # Duplicate check
                existing = db.query(Invoice).filter_by(invoice_no=invoice_no).first()
                if existing:
                    results["duplicates"] += 1
                    continue

                # Parse amount
                amount_raw = str(row["amount"]).replace(",", "").replace("$", "").strip()
                amount = float(amount_raw)
                if amount < 0:
                    results["errors"].append(f"Row {idx}: Negative amount for {invoice_no}")
                    continue

                # Parse due date
                due_date = pd.to_datetime(row["due_date"]).date()

                # Client name
                client_name = str(row.get("client", row.get("client_name", "Unknown"))).strip()

                # Optional fields
                client_email = _clean_email(row.get("email"))
                payment_status = str(row.get("payment_status", "Pending")).strip().title()
                if payment_status not in ["Pending", "Paid", "Escalated", "Legal"]:
                    payment_status = "Pending"
                notes = str(row.get("notes", "")).strip() if pd.notna(row.get("notes")) else None

                invoice = Invoice(
                    invoice_no=invoice_no,
                    client_name=client_name,
                    client_email=client_email,
                    amount=amount,
                    due_date=due_date,
                    payment_status=payment_status,
                    current_stage=0,
                    reminder_count=0,
                    notes=notes,
                    created_at=datetime.utcnow(),
                )
                db.add(invoice)
                results["imported"] += 1

            except Exception as e:
                results["errors"].append(f"Row {idx}: {str(e)}")

    log_csv_import(results["imported"], results["duplicates"], triggered_by)
    logger.info(f"CSV import complete: {results}")
    return results


# ─── Core Processing Engine ───────────────────────────────────────────────────

def process_invoices(triggered_by: str = "manual") -> dict:
    """
    === CENTRAL WORKFLOW ENGINE ===
    
    Called by:
      - APScheduler (daily at 9AM) → triggered_by="scheduler"
      - +1 Day button              → triggered_by="simulation"
      - Manual refresh button      → triggered_by="manual"
    
    Workflow per invoice:
      1. Compute days overdue vs simulated date
      2. Determine escalation stage (deterministic)
      3. Skip if: not overdue, already paid, legal (manual only), already processed today
      4. Generate AI email (Gemini → Ollama → Template)
      5. Persist reminder + update invoice
      6. Write audit log
    """
    simulated_date = get_simulated_date()
    logger.info(f"[PROCESSOR] Starting — date: {simulated_date}, trigger: {triggered_by}")

    results = {
        "simulated_date": str(simulated_date),
        "processed": 0,
        "skipped": 0,
        "escalated": 0,
        "legal_flagged": 0,
        "already_processed": 0,
        "errors": [],
    }

    # Log processing start
    log_event(
        invoice_no="SYSTEM",
        event_type=EVENT_PROCESSING_STARTED,
        event_description=f"Invoice processing started. Simulated date: {simulated_date}.",
        triggered_by=triggered_by,
    )

    with get_db() as db:
        # Fetch all non-paid invoices
        invoices = db.query(Invoice).filter(
            Invoice.payment_status != "Paid"
        ).all()

        for invoice in invoices:
            try:
                days_overdue = (simulated_date - invoice.due_date).days
                prev_stage = invoice.current_stage

                # ── Not yet overdue ──────────────────────────────────────
                if days_overdue <= 0:
                    results["skipped"] += 1
                    continue

                # ── Compute escalation ───────────────────────────────────
                escalation = compute_stage(days_overdue)
                new_stage = escalation.stage

                # ── Legal escalation — flag only, no auto email ──────────
                if new_stage == 5:
                    if prev_stage != 5:
                        invoice.current_stage = 5
                        invoice.payment_status = "Legal"
                        log_legal_flagged(
                            invoice_no=invoice.invoice_no,
                            invoice_id=invoice.id,
                            amount=invoice.amount,
                            days_overdue=days_overdue,
                            triggered_by=triggered_by,
                        )
                        results["legal_flagged"] += 1
                    else:
                        results["skipped"] += 1
                    continue

                # ── Idempotency: already sent today for this stage ───────
                if _reminder_sent_today_for_stage(db, invoice.id, new_stage, simulated_date):
                    results["already_processed"] += 1
                    continue

                # ── Generate AI email ────────────────────────────────────
                gen_result = generate_email(
                    client_name=invoice.client_name,
                    client_email=invoice.client_email or "N/A",
                    invoice_no=invoice.invoice_no,
                    amount=invoice.amount,
                    due_date=invoice.due_date,
                    days_overdue=days_overdue,
                    stage=new_stage,
                    tone=escalation.tone,
                    key_message=escalation.key_message,
                    cta=escalation.cta,
                )

                # ── Persist reminder ─────────────────────────────────────
                reminder = Reminder(
                    invoice_id=invoice.id,
                    stage=new_stage,
                    tone=escalation.tone,
                    subject=gen_result.email.subject,
                    body=gen_result.email.body,
                    generated_at=datetime.utcnow(),
                    send_status="Dry Run Success",
                    llm_provider=gen_result.provider,
                )
                db.add(reminder)

                # ── Update invoice ───────────────────────────────────────
                new_payment_status = get_payment_status_from_stage(new_stage, invoice.payment_status)
                invoice.current_stage = new_stage
                invoice.payment_status = new_payment_status
                invoice.last_reminder_sent = datetime.utcnow()
                invoice.reminder_count = (invoice.reminder_count or 0) + 1

                # ── Audit: stage change ──────────────────────────────────
                if new_stage > (prev_stage or 0):
                    log_stage_escalated(
                        invoice_no=invoice.invoice_no,
                        invoice_id=invoice.id,
                        old_stage=prev_stage or 0,
                        new_stage=new_stage,
                        triggered_by=triggered_by,
                    )
                    results["escalated"] += 1

                # ── Audit: reminder generated ────────────────────────────
                log_reminder_generated(
                    invoice_no=invoice.invoice_no,
                    invoice_id=invoice.id,
                    stage=new_stage,
                    tone=escalation.tone,
                    amount=invoice.amount,
                    triggered_by=triggered_by,
                )

                results["processed"] += 1
                logger.info(
                    f"[PROCESSOR] ✓ {invoice.invoice_no} | Stage {new_stage} | "
                    f"{escalation.tone} | {gen_result.provider}"
                )

            except Exception as e:
                logger.error(f"[PROCESSOR] Error on {invoice.invoice_no}: {e}")
                results["errors"].append(f"{invoice.invoice_no}: {str(e)}")

    # Log processing complete
    log_event(
        invoice_no="SYSTEM",
        event_type=EVENT_PROCESSING_COMPLETED,
        event_description=(
            f"Processing complete. Processed: {results['processed']}, "
            f"Escalated: {results['escalated']}, "
            f"Legal: {results['legal_flagged']}, "
            f"Skipped: {results['skipped']}."
        ),
        triggered_by=triggered_by,
    )

    logger.info(f"[PROCESSOR] Complete: {results}")
    return results


def get_invoice_with_latest_reminder(invoice_id: int) -> Optional[dict]:
    """Fetch an invoice and its most recent reminder for the preview panel."""
    with get_db() as db:
        invoice = db.query(Invoice).filter_by(id=invoice_id).first()
        if not invoice:
            return None

        reminder = (
            db.query(Reminder)
            .filter_by(invoice_id=invoice_id)
            .order_by(Reminder.generated_at.desc())
            .first()
        )

        sim_date = get_simulated_date()
        days_overdue = max(0, (sim_date - invoice.due_date).days)
        escalation = compute_stage(days_overdue)

        return {
            "invoice": {
                "id": invoice.id,
                "invoice_no": invoice.invoice_no,
                "client_name": invoice.client_name,
                "client_email": invoice.client_email,
                "amount": invoice.amount,
                "due_date": str(invoice.due_date),
                "payment_status": invoice.payment_status,
                "current_stage": invoice.current_stage,
                "days_overdue": days_overdue,
                "reminder_count": invoice.reminder_count,
                "last_reminder_sent": str(invoice.last_reminder_sent) if invoice.last_reminder_sent else None,
            },
            "reminder": {
                "stage": reminder.stage if reminder else None,
                "tone": reminder.tone if reminder else None,
                "subject": reminder.subject if reminder else None,
                "body": reminder.body if reminder else None,
                "generated_at": str(reminder.generated_at) if reminder else None,
                "send_status": reminder.send_status if reminder else None,
                "llm_provider": reminder.llm_provider if reminder else None,
            } if reminder else None,
            "escalation": {
                "stage": escalation.stage,
                "tone": escalation.tone,
                "label": escalation.label,
                "color": escalation.color,
                "key_message": escalation.key_message,
                "cta": escalation.cta,
                "requires_manual_review": escalation.requires_manual_review,
            },
        }


def get_dashboard_data() -> dict:
    """Aggregate all data needed for the dashboard in one efficient query."""
    from database.models import Reminder as ReminderModel
    sim_date = get_simulated_date()

    with get_db() as db:
        all_invoices = db.query(Invoice).all()

        rows = []
        for inv in all_invoices:
            days_overdue = max(0, (sim_date - inv.due_date).days) if inv.payment_status != "Paid" else 0
            if inv.payment_status == "Paid":
                days_overdue = 0

            escalation = compute_stage(days_overdue if inv.payment_status != "Paid" else 0)

            # Latest reminder
            latest_reminder = (
                db.query(ReminderModel)
                .filter_by(invoice_id=inv.id)
                .order_by(ReminderModel.generated_at.desc())
                .first()
            )

            rows.append({
                "id": inv.id,
                "invoice_no": inv.invoice_no,
                "client_name": inv.client_name,
                "client_email": inv.client_email or "—",
                "amount": inv.amount,
                "due_date": str(inv.due_date),
                "days_overdue": days_overdue if inv.payment_status != "Paid" else 0,
                "payment_status": inv.payment_status,
                "current_stage": inv.current_stage,
                "stage_label": escalation.label,
                "stage_color": escalation.color,
                "tone": escalation.tone,
                "last_reminder_sent": (
                    inv.last_reminder_sent.strftime("%Y-%m-%d %H:%M") 
                    if inv.last_reminder_sent else "Never"
                ),
                "reminder_count": inv.reminder_count or 0,
                "has_reminder": latest_reminder is not None,
                "send_status": latest_reminder.send_status if latest_reminder else "—",
            })

        # KPI aggregates
        total_clients = len(set(r["client_name"] for r in rows))
        pending = sum(1 for r in rows if r["payment_status"] == "Pending")
        paid = sum(1 for r in rows if r["payment_status"] == "Paid")
        escalated = sum(1 for r in rows if r["payment_status"] == "Escalated")
        legal = sum(1 for r in rows if r["payment_status"] == "Legal")
        total_outstanding = sum(r["amount"] for r in rows if r["payment_status"] != "Paid")

        return {
            "invoices": rows,
            "kpis": {
                "total_clients": total_clients,
                "total_invoices": len(rows),
                "pending": pending,
                "paid": paid,
                "escalated": escalated,
                "legal": legal,
                "total_outstanding": total_outstanding,
            },
            "simulated_date": str(sim_date),
        }


def mark_invoice_paid(invoice_id: int, triggered_by: str = "user") -> bool:
    """Mark an invoice as paid and log the action."""
    with get_db() as db:
        invoice = db.query(Invoice).filter_by(id=invoice_id).first()
        if not invoice:
            return False
        invoice.payment_status = "Paid"
        invoice.current_stage = 0
        log_event(
            invoice_no=invoice.invoice_no,
            invoice_id=invoice.id,
            event_type=EVENT_INVOICE_PAID,
            event_description=f"Invoice {invoice.invoice_no} marked as PAID. Amount: ${invoice.amount:,.2f}.",
            triggered_by=triggered_by,
            amount=invoice.amount,
        )
    return True


def manually_escalate_invoice(invoice_id: int, triggered_by: str = "user") -> bool:
    """Force-escalate an invoice to the next stage."""
    from services.audit_logger import log_manual_escalation
    with get_db() as db:
        invoice = db.query(Invoice).filter_by(id=invoice_id).first()
        if not invoice or invoice.payment_status == "Paid":
            return False
        old_stage = invoice.current_stage or 0
        new_stage = min(old_stage + 1, 5)
        invoice.current_stage = new_stage
        if new_stage == 5:
            invoice.payment_status = "Legal"
        elif new_stage >= 3:
            invoice.payment_status = "Escalated"
        log_manual_escalation(
            invoice_no=invoice.invoice_no,
            invoice_id=invoice.id,
            new_stage=new_stage,
            triggered_by=triggered_by,
        )
    return True
