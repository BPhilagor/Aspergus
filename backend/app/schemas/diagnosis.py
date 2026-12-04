"""Response schema of the diagnosis agent (STAT-03)."""

from pydantic import BaseModel

from app.llm.client import ChatMessage


class DiagnosisOut(BaseModel):
    """Natural-language summary of class gaps, with its provenance."""

    summary: str
    model: str
    prompt_version: str
    sent_to_model: list[ChatMessage]
