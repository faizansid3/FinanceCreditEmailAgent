"""
SQLAlchemy ORM models for Finance Credit Agent.
Tables: invoices, reminders, audit_logs, simulation_state
"""

from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, Date, DateTime,
    Text, ForeignKey, Boolean, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Invoice(Base):
    """Core invoice entity — single source of truth for payment tracking."""
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_no = Column(String(50), unique=True, nullable=False, index=True)
    client_name = Column(String(200), nullable=False)
    client_email = Column(String(200), nullable=True)
    amount = Column(Float, nullable=False)
    due_date = Column(Date, nullable=False)
    payment_status = Column(String(50), default="Pending")  # Pending | Paid | Escalated | Legal
    current_stage = Column(Integer, default=0)              # 0=Not Due, 1-4=Stages, 5=Legal
    last_reminder_sent = Column(DateTime, nullable=True)
    reminder_count = Column(Integer, default=0)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    reminders = relationship("Reminder", back_populates="invoice", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="invoice", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Invoice {self.invoice_no} | {self.client_name} | ${self.amount:,.2f} | {self.payment_status}>"


class Reminder(Base):
    """Stores every AI-generated reminder email for full audit trail."""
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False)
    stage = Column(Integer, nullable=False)
    tone = Column(String(100), nullable=False)
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    generated_at = Column(DateTime, default=datetime.utcnow)
    send_status = Column(String(50), default="Generated")  # Generated | Pending Approval | Dry Run Success | Sent | Rejected
    approved_by = Column(String(100), nullable=True)
    llm_provider = Column(String(50), nullable=True)       # gemini | ollama | template

    # Relationships
    invoice = relationship("Invoice", back_populates="reminders")

    def __repr__(self):
        return f"<Reminder Invoice#{self.invoice_id} Stage{self.stage} | {self.send_status}>"


class AuditLog(Base):
    """Immutable audit trail — every system action recorded here."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True)
    invoice_no = Column(String(50), nullable=False, index=True)
    event_type = Column(String(100), nullable=False)       # Reminder Generated | Stage Escalated | Email Approved | etc.
    event_description = Column(Text, nullable=False)
    tone = Column(String(100), nullable=True)
    send_status = Column(String(50), nullable=True)
    triggered_by = Column(String(100), default="system")   # system | scheduler | simulation | manual | user
    stage = Column(Integer, nullable=True)
    amount = Column(Float, nullable=True)                  # snapshot for audit
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationship
    invoice = relationship("Invoice", back_populates="audit_logs")

    def __repr__(self):
        return f"<AuditLog {self.event_type} | {self.invoice_no} | {self.timestamp}>"


class SimulationState(Base):
    """Stores the current simulated date for demo/test progression."""
    __tablename__ = "simulation_state"

    id = Column(Integer, primary_key=True, default=1)
    current_simulated_date = Column(Date, default=date.today)
    days_advanced = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<SimulationState date={self.current_simulated_date} +{self.days_advanced}d>"
