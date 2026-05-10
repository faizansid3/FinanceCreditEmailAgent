"""
Database engine, session factory, and initialization helpers.
Uses SQLite via SQLAlchemy.
"""

import os
import logging
from datetime import date
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from database.models import Base, SimulationState

logger = logging.getLogger(__name__)

# ─── Database Path ────────────────────────────────────────────────────────────
DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "finance_agent.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

# ─── Engine (Singleton) ───────────────────────────────────────────────────────
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=False,
)

# Enable WAL mode for better concurrent read performance
@event.listens_for(engine, "connect")
def _enable_wal(dbapi_conn, connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

# ─── Session Factory ──────────────────────────────────────────────────────────
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_db() -> None:
    """Create all tables if they don't exist. Safe to call multiple times."""
    Base.metadata.create_all(bind=engine)
    _seed_simulation_state()
    logger.info(f"Database initialized at: {DB_PATH}")


def _seed_simulation_state() -> None:
    """Ensure a simulation state row exists (singleton pattern)."""
    with get_db() as db:
        state = db.query(SimulationState).filter_by(id=1).first()
        if not state:
            state = SimulationState(
                id=1,
                current_simulated_date=date.today(),
                days_advanced=0,
            )
            db.add(state)
            db.commit()
            logger.info(f"Simulation state seeded: {date.today()}")


@contextmanager
def get_db():
    """Context manager providing a transactional DB session."""
    db: Session = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_db_session() -> Session:
    """Return a raw session (caller is responsible for closing)."""
    return SessionLocal()
