# Technical Stack & Decision Log

## Finance Credit Follow-Up Email Agent — Task 2

---

## 1. LLM Choice

### Primary: Google Gemini 1.5 Flash

| Property | Value |
|----------|-------|
| Model | `gemini-1.5-flash` |
| Provider | Google AI (via `langchain-google-genai`) |
| Context Window | 1,000,000 tokens |
| Speed | Fast (optimized for production throughput) |
| Cost | ~$0.075/1M input tokens (significantly cheaper than GPT-4o) |

**Why Gemini 1.5 Flash over alternatives:**
- **vs GPT-4o**: 10x cheaper, 1M context vs 128K, adequate for structured email tasks
- **vs Claude 3.5 Sonnet**: Lower cost, Google ecosystem integration
- **vs Llama 3 (local)**: Faster inference, no GPU required in production
- **Tool calling**: Supports structured output natively via LangChain
- **Rate limits**: For a finance team processing ~100 invoices/day, Flash is sufficient

### Fallback: Ollama (llama3 / mistral)

Automatically triggered when Gemini:
- Throws `GoogleAPIError`
- Returns HTTP 429 (rate limit)
- Times out

**Why Ollama:**
- Zero cost — runs entirely locally
- No data leaves the machine (PII concern for finance data)
- llama3 produces professional-quality email at acceptable length

### Safety Net: Template-Based Emails

If both LLMs fail, a deterministic Python template generates the email.
This ensures the workflow never fails silently — the system always produces output.

---

## 2. Agent Framework

### LangChain 0.2 (LangChain Core + Community)

**Architecture: Structured Chain (not ReAct loop)**

This is intentionally NOT a ReAct agent. Reasoning:
- ReAct agents are designed for tool-calling and dynamic reasoning
- Email generation is a **deterministic pipeline** — stage is computed first, then email written
- Using a simple `Prompt → LLM → PydanticOutputParser` chain is faster, cheaper, and more reliable

**Agent Flow:**
```
Invoice Data
    ↓
escalation_engine.compute_stage(days_overdue)     ← DETERMINISTIC
    ↓
EscalationResult(stage, tone, key_message, cta)
    ↓
ChatPromptTemplate.from_messages([...])
    ↓
ChatGoogleGenerativeAI (Gemini 1.5 Flash)
    ↓
PydanticOutputParser(EmailOutput)
    ↓
EmailOutput(subject: str, body: str)             ← VALIDATED
    ↓
Saved to SQLite + Audit Log
```

**Key LangChain Components Used:**
- `ChatPromptTemplate` — structured, injection-safe prompts
- `PydanticOutputParser` — schema enforcement, no hallucination
- `SQLiteCache` — reduces API costs in dev/demo (~80% cache hit rate after first run)
- LangSmith tracing — request-level observability

---

## 3. Prompt Design

### System Prompt Strategy

The system prompt enforces 5 strict rules that prevent hallucination:

1. Use ONLY provided invoice data
2. No invented payment links or reference numbers
3. No invented names, dates, or amounts
4. Match the specified tone exactly
5. Sign off as "Finance & Collections Team"

### Prompt Injection Prevention

All user-supplied fields (client name, invoice number, etc.) are sanitized before injection:
- HTML tags stripped (`re.sub(r"<[^>]+>", "", ...)`)
- Common injection phrases removed (`ignore previous instructions`, etc.)
- Fields truncated to maximum lengths
- Only our internal escalation constants (not user input) determine tone

### Structured Output

```python
class EmailOutput(BaseModel):
    subject: str = Field(description="max 100 chars")
    body: str = Field(description="150-300 words, professional")
```

The parser enforces this schema — if the LLM returns malformed JSON, it triggers the fallback chain.

### Sample Prompts by Stage

**Stage 1 (Warm):**
> "Be warm, assume the client simply forgot. Express understanding. Use positive language. No pressure."

**Stage 4 (Stern):**
> "This is the final automated reminder. Be stern and urgent. Clearly state the consequence of legal escalation. Demand immediate action."

---

## 4. Security Mitigations

### Mandatory Security Assessment

| Risk | Description | Mitigation Strategy |
|------|-------------|---------------------|
| **Prompt Injection** | Malicious input manipulating agent | Input sanitization (HTML strip, length limits), structured output parsers with validation, invoice data injected as template variables not free text |
| **Data Privacy / PII** | Invoice/email data contains personal info | Local SQLite storage only, PII fields truncated in log messages, no plaintext PII in cloud LLM prompts beyond what's operationally necessary |
| **API Key Exposure** | LLM keys leaked in code | `.env` + `python-dotenv`, `.env` added to `.gitignore`, `.env.example` committed instead, no hardcoded keys anywhere in source |
| **Hallucination Risk** | LLM generating false invoice data | Structured Pydantic output, invoice data explicitly passed as variables (not embedded in prompt text), confidence thresholds |
| **Unauthorised Access** | Anyone triggering agent endpoint | Streamlit runs locally on `localhost`, no exposed API endpoints, session state guards |
| **Email Spoofing** | Emails appearing from wrong sender | Dry-run mode only — no SMTP integration, all emails marked "Dry Run Success", SPF/DKIM would be required before production |
| **Data Integrity** | Audit logs tampered with | Append-only audit_logs table, no UPDATE/DELETE operations on audit entries, WAL mode on SQLite |

---

## 5. Escalation Logic — Why Deterministic?

The escalation stage computation is **100% code-based** (not AI):

```python
def compute_stage(days_overdue: int) -> EscalationResult:
    if days_overdue <= 0:      return STAGE_NOT_DUE
    elif days_overdue <= 7:    return STAGE_1  # Warm & Friendly
    elif days_overdue <= 14:   return STAGE_2  # Polite but Firm
    elif days_overdue <= 21:   return STAGE_3  # Formal & Serious
    elif days_overdue <= 30:   return STAGE_4  # Stern & Urgent
    else:                      return STAGE_LEGAL
```

**Why not AI-based escalation?**
- Finance/legal decisions must be **auditable** and **reproducible**
- AI escalation would introduce non-determinism — same invoice on same day could get different stages
- Regulatory compliance requires deterministic, documented decision logic
- Human-in-the-loop (Stage 5 / Legal) is mandatory before legal action

---

## 6. Caching Strategy (LangChain SQLiteCache)

During development and demo, the same invoice at the same stage will be processed multiple times. Without caching:
- Each run costs ~$0.001 per email (Gemini Flash)
- 25 invoices × 10 demo runs = $0.25 per session

With SQLiteCache:
- First run: API call made, result cached
- Subsequent runs: cache hit, zero API cost
- Cache is keyed on: (prompt_template + all input variables)
- Cache DB: `.langchain_cache.db` (gitignored)

---

## 7. LangSmith Observability

LangSmith provides:
- Request-level tracing for every LLM call
- Prompt/response inspection
- Latency metrics
- Error tracking

Configuration:
```env
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=lsv2_pt_...
LANGCHAIN_PROJECT=finance-credit-agent
```

Traces are viewable at: https://smith.langchain.com

---

## 8. APScheduler Design

The scheduler runs `process_invoices(triggered_by="scheduler")` daily at 09:00 UTC.

**Key design**: The `+1 Day` button calls the **exact same function** as the scheduler:
```python
# Scheduler:
lambda: process_invoices(triggered_by="scheduler")

# +1 Day button:
process_invoices(triggered_by="simulation")

# Manual button:
process_invoices(triggered_by="manual")
```

Only the `triggered_by` parameter differs — zero business logic duplication.

---

## 9. Database Design Decisions

### SQLite over PostgreSQL
- Zero configuration — no server needed
- WAL (Write-Ahead Logging) mode enabled for concurrent reads
- Suitable for ~10,000 invoices (well within demo/small-team scope)
- Upgrade path: swap SQLAlchemy engine URL to PostgreSQL when needed

### WAL Mode
```python
cursor.execute("PRAGMA journal_mode=WAL")
cursor.execute("PRAGMA foreign_keys=ON")
```
Enables concurrent read/write access from Streamlit's multi-threaded model.

### Idempotency Guard
Before generating a reminder, the system checks:
```python
_reminder_sent_today_for_stage(db, invoice_id, stage, today)
```
This prevents duplicate emails if `process_invoices()` is called multiple times on the same day.
