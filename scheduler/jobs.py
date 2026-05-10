"""
APScheduler job definitions.

Production: Runs process_invoices() every day at 09:00 local time.
Demo:       Replaced by the +1 Day button which calls the same function.

The SAME process_invoices() is used in both cases — zero logic duplication.
"""

import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def get_scheduler() -> BackgroundScheduler:
    """Return the singleton scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler(
            job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 300},
            timezone="UTC",
        )
    return _scheduler


def start_scheduler() -> BackgroundScheduler:
    """
    Start the background scheduler with the daily invoice processing job.
    Safe to call multiple times — idempotent.
    """
    from services.invoice_processor import process_invoices

    scheduler = get_scheduler()

    if scheduler.running:
        logger.info("[SCHEDULER] Already running.")
        return scheduler

    # Daily 9AM job
    scheduler.add_job(
        func=lambda: process_invoices(triggered_by="scheduler"),
        trigger=CronTrigger(hour=9, minute=0),
        id="daily_invoice_processing",
        name="Daily Invoice Processing — 9AM",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("[SCHEDULER] Started. Daily job scheduled at 09:00 UTC.")
    return scheduler


def stop_scheduler() -> None:
    """Gracefully stop the scheduler."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("[SCHEDULER] Stopped.")
    _scheduler = None
