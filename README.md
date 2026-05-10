# 💳 Finance Credit Follow-Up Email Agent

> **Task 2** — AI-Powered Finance Collections Dashboard  
> An enterprise-grade accounts receivable automation platform built with Python, Streamlit, LangChain, and Gemini 1.5 Flash.

[![Python](https://img.shields.io/badge/Python-3.11+-blue)](https://python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-red)](https://streamlit.io)
[![LangChain](https://img.shields.io/badge/LangChain-0.2+-green)](https://langchain.com)
[![Gemini](https://img.shields.io/badge/Gemini-1.5_Flash-orange)](https://ai.google.dev)

---

## 🎯 Project Overview

This platform automates credit follow-up workflows for finance/accounts receivable teams by:

1. **Ingesting** invoice data from CSV into SQLite
2. **Computing** deterministic escalation stages based on days overdue
3. **Generating** AI-personalized reminder emails via Gemini 1.5 Flash
4. **Logging** every action to an immutable audit trail
5. **Simulating** time progression for demo/testing purposes
6. **Scheduling** daily automated processing via APScheduler

The application operates in **dry-run mode by default** — no real emails are sent.

---

## 🏗 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         STREAMLIT FRONTEND (app.py)                     │
│  ┌──────────────┐  ┌─────────────────────┐  ┌─────────────────────┐   │
│  │   Sidebar    │  │  Operations Dashboard│  │    Audit Log Tab    │   │
│  │  CSV Upload  │  │  KPI Cards + Charts  │  │  Activity Feed      │   │
│  │  +1 Day Btn  │  │  Invoice Table       │  │  Event Filters      │   │
│  │  Process Now │  │  Email Preview Panel │  │  Event Stats        │   │
│  └──────┬───────┘  └──────────┬──────────┘  └─────────────────────┘   │
└─────────┼────────────────────┼─────────────────────────────────────────┘
          │                    │
          ▼                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     CORE WORKFLOW ENGINE                                │
│                    process_invoices()                                   │
│  Called by: APScheduler │ +1 Day Button │ Manual Trigger              │
│                                                                         │
│  1. get_simulated_date()                                                │
│  2. Load non-paid invoices from SQLite                                  │
│  3. compute_stage(days_overdue) → deterministic escalation              │
│  4. generate_email() → Gemini → Ollama → Template                      │
│  5. Save reminder + update invoice                                      │
│  6. log_event() → SQLite audit trail                                   │
└────────┬────────────────────────────────────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────┐   ┌──────────────────────────────┐
│     ESCALATION ENGINE              │   │      AI EMAIL GENERATOR      │
│  (Deterministic — No AI)           │   │  LangChain + Pydantic        │
│  0d: Not Due                       │   │  Primary: Gemini 1.5 Flash   │
│  1-7d: Stage 1 — Warm & Friendly   │   │  Fallback: Ollama llama3     │
│  8-14d: Stage 2 — Polite but Firm  │   │  Safety: Template fallback   │
│  15-21d: Stage 3 — Formal & Serious│   │  Cache: SQLite LangChain     │
│  22-30d: Stage 4 — Stern & Urgent  │   │  Tracing: LangSmith          │
│  30+d: Legal Escalation            │   └──────────────────────────────┘
└────────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────┐
│          SQLite Database           │
│  ┌──────────┐  ┌───────────────┐  │
│  │ invoices │  │   reminders   │  │
│  ├──────────┤  ├───────────────┤  │
│  │audit_logs│  │sim_state      │  │
│  └──────────┘  └───────────────┘  │
└────────────────────────────────────┘
```

---

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/finance-credit-agent.git
cd finance-credit-agent/finance_credit_agent
```

### 2. Create Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your API keys
```

Required keys in `.env`:
```env
GEMINI_API_KEY=your-gemini-api-key
LANGCHAIN_API_KEY=your-langsmith-api-key  # Optional
```

### 5. Run the Application

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

---

## 📋 Features

### Core Features
| Feature | Description |
|---------|-------------|
| **CSV Ingestion** | Upload invoice CSV → import to SQLite |
| **Dashboard KPIs** | 5 real-time metric cards |
| **Status Pie Chart** | Invoice distribution visualization |
| **Escalation Bar Chart** | Stage distribution visualization |
| **Operations Table** | Filterable, sortable, paginated invoice grid |
| **Email Preview** | Enterprise approval workflow panel |
| **Audit Trail** | Immutable chronological event log |
| **+1 Day Simulation** | Accelerated time progression for demo |
| **AI Email Generation** | Gemini 1.5 Flash with Ollama fallback |
| **Dry Run Mode** | No real emails sent |

### Escalation Stages
| Stage | Trigger | Tone | Color |
|-------|---------|------|-------|
| Stage 1 | 1–7 days overdue | Warm & Friendly | 🟢 Green |
| Stage 2 | 8–14 days overdue | Polite but Firm | 🟡 Amber |
| Stage 3 | 15–21 days overdue | Formal & Serious | 🟠 Orange |
| Stage 4 | 22–30 days overdue | Stern & Urgent | 🔴 Red |
| Legal | 30+ days overdue | Manual Review Only | ⚫ Dark Red |

---

## 📁 Project Structure

```
finance_credit_agent/
├── app.py                    # Main Streamlit entry point
├── requirements.txt
├── .env                      # API keys (gitignored)
├── .env.example              # Template for repo
├── .streamlit/
│   └── config.toml           # Dark finance theme
├── database/
│   ├── models.py             # SQLAlchemy ORM (4 tables)
│   └── db.py                 # Session management + WAL mode
├── services/
│   ├── invoice_processor.py  # ★ Core process_invoices() engine
│   ├── escalation_engine.py  # Deterministic stage computation
│   ├── email_generator.py    # LangChain + Gemini/Ollama
│   ├── audit_logger.py       # Immutable event logging
│   └── simulation_engine.py  # Virtual date management
├── ui/
│   ├── dashboard.py          # KPI cards, CSS, preview panel
│   ├── charts.py             # Plotly dark charts
│   └── tables.py             # Operations table
├── scheduler/
│   └── jobs.py               # APScheduler (daily 9AM cron)
├── data/
│   └── sample_invoices.csv   # 25 sample invoices
└── logs/                     # Application logs
```

---

## 🔒 Security

See [TECHNICAL_DECISIONS.md](TECHNICAL_DECISIONS.md) for full security documentation.

| Risk | Mitigation |
|------|-----------|
| Prompt Injection | Structured LangChain templates, input sanitization |
| Data Privacy | Local SQLite, PII masking in logs |
| API Key Exposure | `.env` + python-dotenv, `.env` in `.gitignore` |
| Hallucination | Pydantic output schema, invoice-only data in prompts |
| Email Spoofing | Dry-run mode only — no SMTP |

---

## 🛠 Tech Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| Frontend | Streamlit | Rapid finance dashboard, no JS needed |
| Backend | Python 3.11+ | Type hints, dataclasses, modern stdlib |
| Database | SQLite + SQLAlchemy | Zero-config, WAL mode, full ORM |
| Data | pandas | CSV ingestion, data manipulation |
| Charts | Plotly | Interactive dark-theme finance charts |
| LLM Primary | Gemini 1.5 Flash | Cost, speed, 1M context window |
| LLM Fallback | Ollama llama3 | Local, no API cost |
| LLM Framework | LangChain 0.2 | Prompt templates, Pydantic parsers, caching |
| LLM Cache | LangChain SQLiteCache | Reduce API costs during dev/demo |
| Observability | LangSmith | Request tracing for bonus marks |
| Scheduling | APScheduler | Daily 9AM cron job |

---

## 📊 Sample Output

After loading sample data and clicking "+1 Day" 3–4 times, you'll see:
- Stage 1 emails for recently overdue invoices (Warm & Friendly tone)
- Stage 2–3 escalations for 8–21 day invoices
- Legal flags for 30+ day invoices (no auto email)
- Full audit trail in the Audit Log tab

---

## 🤝 Contributing

1. Fork the repo
2. Create a feature branch
3. Commit your changes
4. Open a Pull Request

---

## 📄 License

MIT License — see LICENSE file for details.

---

*Built for Task 2: Finance Credit Follow-Up Email Agent*  
*Gemini 1.5 Flash · LangChain · Streamlit · SQLite · APScheduler*
