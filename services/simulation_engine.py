"""
Simulation Engine — manages the virtual time clock for demo/testing.
Allows "+1 Day" progression without waiting for real time.
"""

import logging
from datetime import date, timedelta, datetime

from database.db import get_db
from database.models import SimulationState

logger = logging.getLogger(__name__)


def get_simulated_date() -> date:
    """
    Return the current simulated date.
    Initializes to today if no state exists.
    """
    with get_db() as db:
        state = db.query(SimulationState).filter_by(id=1).first()
        if not state:
            today = date.today()
            state = SimulationState(id=1, current_simulated_date=today, days_advanced=0)
            db.add(state)
            db.flush()
            return today
        return state.current_simulated_date


def advance_simulated_date(days: int = 1) -> tuple:
    """
    Increment the simulated date by `days`.
    Returns (old_date, new_date).
    """
    with get_db() as db:
        state = db.query(SimulationState).filter_by(id=1).first()
        if not state:
            state = SimulationState(id=1, current_simulated_date=date.today(), days_advanced=0)
            db.add(state)
            db.flush()

        old_date = state.current_simulated_date
        new_date = old_date + timedelta(days=days)

        state.current_simulated_date = new_date
        state.days_advanced = (state.days_advanced or 0) + days
        state.last_updated = datetime.utcnow()

        logger.info(f"[SIMULATION] Date advanced: {old_date} → {new_date} (+{days}d)")
        return old_date, new_date


def reset_simulated_date() -> date:
    """Reset the simulation clock back to today."""
    with get_db() as db:
        state = db.query(SimulationState).filter_by(id=1).first()
        today = date.today()
        if state:
            state.current_simulated_date = today
            state.days_advanced = 0
            state.last_updated = datetime.utcnow()
        else:
            state = SimulationState(id=1, current_simulated_date=today, days_advanced=0)
            db.add(state)
        logger.info(f"[SIMULATION] Reset to real date: {today}")
        return today


def get_simulation_info() -> dict:
    """Return simulation metadata for display."""
    with get_db() as db:
        state = db.query(SimulationState).filter_by(id=1).first()
        if not state:
            return {
                "current_date": date.today(),
                "real_date": date.today(),
                "days_advanced": 0,
                "is_simulating": False,
            }
        real_today = date.today()
        sim_date = state.current_simulated_date
        return {
            "current_date": sim_date,
            "real_date": real_today,
            "days_advanced": state.days_advanced or 0,
            "is_simulating": sim_date != real_today,
        }
