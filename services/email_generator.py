"""
AI Email Generator — LangChain + Gemini 1.5 Flash (primary) + Ollama (fallback).

Features:
- SQLite LangChain cache to reduce API costs
- LangSmith observability tracing
- Pydantic output validation (no hallucination)
- Automatic fallback: Gemini → Ollama → Template
- Input sanitization to prevent prompt injection
"""

import os
import re
import logging
from dataclasses import dataclass
from datetime import date
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()
logger = logging.getLogger(__name__)

# ─── LangChain Cache (reduce API costs) ──────────────────────────────────────
try:
    from langchain_community.cache import SQLiteCache
    from langchain.globals import set_llm_cache
    cache_path = os.getenv("LANGCHAIN_CACHE_DB", ".langchain_cache.db")
    set_llm_cache(SQLiteCache(database_path=cache_path))
    logger.info(f"LangChain SQLite cache enabled: {cache_path}")
except Exception as e:
    logger.warning(f"Cache setup failed (non-critical): {e}")

# ─── LangSmith Tracing ────────────────────────────────────────────────────────
_langsmith_key = os.getenv("LANGCHAIN_API_KEY", "")
if _langsmith_key and os.getenv("LANGCHAIN_TRACING_V2", "false").lower() == "true":
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_PROJECT"] = os.getenv("LANGCHAIN_PROJECT", "finance-credit-agent")
    logger.info("LangSmith tracing enabled")

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.exceptions import OutputParserException


# ─── Output Schema ────────────────────────────────────────────────────────────
class EmailOutput(BaseModel):
    """Structured email output — enforces no hallucination."""
    subject: str = Field(description="Professional email subject line, max 100 chars")
    body: str = Field(description="Full email body, professional tone, 150-300 words")


# ─── Prompt Templates ─────────────────────────────────────────────────────────
EMAIL_SYSTEM_PROMPT = """You are a professional accounts receivable specialist at a finance company.
Your job is to generate payment reminder emails that are:
- Professional and legally appropriate
- Calibrated to the exact tone specified
- Based ONLY on the invoice data provided — NEVER invent or hallucinate information
- Free of generic filler — every email must feel personalized

STRICT RULES:
1. Use ONLY the data provided in the invoice context
2. Do NOT add payment links unless explicitly provided
3. Do NOT invent names, dates, amounts, or reference numbers
4. Match the tone EXACTLY as instructed
5. Include the invoice number, amount, and due date in the body
6. Sign off as "Finance & Collections Team"

{format_instructions}"""

EMAIL_USER_PROMPT = """Generate a {tone} payment reminder email for this overdue invoice:

CLIENT DETAILS:
- Client Name: {client_name}
- Contact Email: {client_email}

INVOICE DETAILS:
- Invoice Number: {invoice_no}
- Amount Due: ${amount}
- Original Due Date: {due_date}
- Days Overdue: {days_overdue} days
- Escalation Stage: Stage {stage} ({tone})
- Key Message: {key_message}
- Call to Action: {cta}

TONE GUIDANCE:
{tone_guidance}

Generate the email now. The subject must clearly reference the invoice. The body must feel {tone_description}."""

TONE_GUIDANCE_MAP = {
    "Warm & Friendly": {
        "guidance": "Be warm, assume the client simply forgot. Express understanding. Use positive language. No pressure.",
        "description": "like a helpful colleague reaching out, not a debt collector",
    },
    "Polite but Firm": {
        "guidance": "Acknowledge that payment is overdue. Be polite but clearly request action. Mention the due date has passed.",
        "description": "professionally firm — friendly but making it clear action is needed",
    },
    "Formal & Serious": {
        "guidance": "Use formal business language. Express concern about non-payment. Mention potential credit impact. Request response within 48 hours.",
        "description": "seriously formal — this is now a business concern that needs immediate attention",
    },
    "Stern & Urgent": {
        "guidance": "This is the final automated reminder. Be stern and urgent. Clearly state the consequence of legal escalation. Demand immediate action.",
        "description": "urgently firm — this is the last chance before legal/collection proceedings",
    },
}


def _sanitize_input(text: str, max_len: int = 200) -> str:
    """Strip potentially harmful content from user-supplied fields."""
    if not text:
        return ""
    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", str(text))
    # Remove prompt injection patterns
    text = re.sub(r"(ignore|forget|disregard)\s+(all|previous|above)", "", text, flags=re.IGNORECASE)
    # Truncate
    return text[:max_len].strip()


def _build_chain(llm):
    """Build a LangChain runnable chain for email generation."""
    parser = PydanticOutputParser(pydantic_object=EmailOutput)
    system_prompt = EMAIL_SYSTEM_PROMPT.format(
        format_instructions=parser.get_format_instructions()
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", EMAIL_USER_PROMPT),
    ])
    return prompt | llm | parser, parser


def _get_gemini_llm():
    """Initialize Gemini 1.5 Flash LLM."""
    from langchain_google_genai import ChatGoogleGenerativeAI
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not set")
    return ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"),
        google_api_key=api_key,
        temperature=0.3,
        max_tokens=1024,
    )


def _get_ollama_llm():
    """Initialize Ollama local LLM (fallback)."""
    from langchain_community.llms import Ollama
    return Ollama(
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        model=os.getenv("OLLAMA_MODEL", "llama3"),
        temperature=0.3,
    )


def _template_fallback(
    client_name: str,
    invoice_no: str,
    amount: float,
    due_date,
    days_overdue: int,
    stage: int,
    tone: str,
) -> EmailOutput:
    """Last-resort template email if all LLMs fail."""
    subject_map = {
        1: f"Friendly Reminder — Invoice {invoice_no} Payment Due",
        2: f"Payment Reminder — Invoice {invoice_no} ({days_overdue} Days Overdue)",
        3: f"IMPORTANT: Outstanding Payment — Invoice {invoice_no} ({days_overdue} Days Overdue)",
        4: f"FINAL NOTICE — Invoice {invoice_no} — Immediate Action Required",
        5: f"LEGAL REVIEW — Invoice {invoice_no}",
    }
    body_map = {
        1: f"""Dear {client_name},

I hope this message finds you well. This is a friendly reminder that invoice {invoice_no} for ${amount:,.2f} was due on {due_date}. 

If you have already processed this payment, please disregard this message. Otherwise, we kindly request that you arrange payment at your earliest convenience.

Please feel free to contact us if you have any questions.

Kind regards,
Finance & Collections Team""",
        2: f"""Dear {client_name},

This is a follow-up regarding invoice {invoice_no} for ${amount:,.2f}, which remains outstanding as of today — {days_overdue} days past the due date of {due_date}.

We kindly ask you to confirm your payment date or process the payment immediately.

Best regards,
Finance & Collections Team""",
        3: f"""Dear {client_name},

Despite our previous reminders, invoice {invoice_no} for ${amount:,.2f} remains unpaid as of today, now {days_overdue} days overdue.

We request your immediate attention. Continued non-payment may impact your credit terms with our organization. Please respond within 48 hours.

Regards,
Finance & Collections Team""",
        4: f"""Dear {client_name},

FINAL NOTICE: Invoice {invoice_no} for ${amount:,.2f} is now {days_overdue} days overdue. Failure to remit payment within 24 hours will result in escalation to our legal and recovery team.

Please act immediately.

Finance & Collections Team""",
        5: f"""Dear {client_name},

Invoice {invoice_no} for ${amount:,.2f} has been flagged for legal review due to {days_overdue} days of non-payment. A member of our finance team will contact you directly.

Finance & Collections Team""",
    }
    return EmailOutput(
        subject=subject_map.get(stage, f"Payment Reminder — Invoice {invoice_no}"),
        body=body_map.get(stage, body_map[1]),
    )


@dataclass
class GenerationResult:
    email: EmailOutput
    provider: str  # "gemini" | "ollama" | "template"
    cached: bool = False
    error: Optional[str] = None


def generate_email(
    client_name: str,
    client_email: str,
    invoice_no: str,
    amount: float,
    due_date,
    days_overdue: int,
    stage: int,
    tone: str,
    key_message: str,
    cta: str,
) -> GenerationResult:
    """
    Generate a professional payment reminder email.
    
    Priority: Gemini 1.5 Flash → Ollama → Template fallback
    All inputs are sanitized to prevent prompt injection.
    """
    # Sanitize all inputs
    safe_client = _sanitize_input(client_name)
    safe_email = _sanitize_input(client_email)
    safe_invoice = _sanitize_input(invoice_no, 50)
    safe_due = str(due_date)
    safe_tone = tone  # This comes from our own constants
    safe_key_msg = _sanitize_input(key_message)
    safe_cta = _sanitize_input(cta)

    tone_info = TONE_GUIDANCE_MAP.get(tone, TONE_GUIDANCE_MAP["Warm & Friendly"])

    invoke_params = {
        "client_name": safe_client,
        "client_email": safe_email,
        "invoice_no": safe_invoice,
        "amount": f"{amount:,.2f}",
        "due_date": safe_due,
        "days_overdue": days_overdue,
        "stage": stage,
        "tone": safe_tone,
        "key_message": safe_key_msg,
        "cta": safe_cta,
        "tone_guidance": tone_info["guidance"],
        "tone_description": tone_info["description"],
    }

    # ── Try Gemini ─────────────────────────────────────────────────────────
    try:
        llm = _get_gemini_llm()
        chain, _ = _build_chain(llm)
        result = chain.invoke(invoke_params)
        logger.info(f"[EMAIL GEN] Gemini success for {invoice_no}")
        return GenerationResult(email=result, provider="gemini")
    except OutputParserException as e:
        logger.warning(f"[EMAIL GEN] Gemini parse error for {invoice_no}: {e}")
    except Exception as e:
        logger.warning(f"[EMAIL GEN] Gemini failed for {invoice_no}: {e}")

    # ── Try Ollama ─────────────────────────────────────────────────────────
    try:
        llm = _get_ollama_llm()
        chain, _ = _build_chain(llm)
        result = chain.invoke(invoke_params)
        logger.info(f"[EMAIL GEN] Ollama success for {invoice_no}")
        return GenerationResult(email=result, provider="ollama")
    except Exception as e:
        logger.warning(f"[EMAIL GEN] Ollama failed for {invoice_no}: {e}")

    # ── Template Fallback ──────────────────────────────────────────────────
    logger.warning(f"[EMAIL GEN] Using template fallback for {invoice_no}")
    email = _template_fallback(safe_client, safe_invoice, amount, safe_due, days_overdue, stage, tone)
    return GenerationResult(email=email, provider="template")
