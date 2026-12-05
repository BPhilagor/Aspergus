"""Course excerpts given to the agents and the citations they produce (TUT-03, D-35).

Shared by the tutor, the generator and the remediation reminder.
"""

import re
from collections.abc import Iterable
from typing import Final

from sqlmodel import Session, select

from app.llm.retrieval import RetrievedChunk
from app.models.document import Document, DocumentChunk
from app.schemas.citation import CitationOut
from app.services.documents import citation_for

CITATION_PATTERN: Final[re.Pattern[str]] = re.compile(r"\[(doc:\d+#\d+)\]")
LABEL_PATTERN: Final[re.Pattern[str]] = re.compile(r"doc:(\d+)#(\d+)")
NO_EXCERPT: Final[str] = "(none)"


def format_excerpts(retrieved: list[RetrievedChunk]) -> str:
    """Render retrieved chunks with their citation labels, for a prompt.

    Args:
        retrieved: Chunks selected for the request.

    Returns:
        One labelled excerpt per paragraph, or a "none" marker.
    """
    if not retrieved:
        return NO_EXCERPT
    return "\n\n".join(
        f"[{citation_for(r.chunk.document_id, r.chunk.index)}] {r.chunk.text}" for r in retrieved
    )


def retrieved_labels(retrieved: list[RetrievedChunk]) -> frozenset[str]:
    """List the labels of the chunks given to a model, the only ones it may cite.

    Args:
        retrieved: Chunks given to the model.

    Returns:
        Their citation labels.
    """
    return frozenset(citation_for(r.chunk.document_id, r.chunk.index) for r in retrieved)


def cited_labels(text: str, allowed: frozenset[str]) -> list[str]:
    """Find the ``[doc:x#y]`` citations of a reply, dropping invented ones.

    Args:
        text: Model reply.
        allowed: Labels of the chunks given to the model.

    Returns:
        The cited labels, without duplicates, in order of appearance.
    """
    return list(dict.fromkeys(c for c in CITATION_PATTERN.findall(text) if c in allowed))


def parse_label(label: str) -> tuple[int, int] | None:
    """Split a citation label into document id and chunk index.

    Args:
        label: Label such as ``doc:3#2``.

    Returns:
        ``(3, 2)``, or None if the label is malformed.
    """
    match = LABEL_PATTERN.fullmatch(label)
    return (int(match.group(1)), int(match.group(2))) if match else None


def sources_for_labels(db: Session, labels: Iterable[str]) -> list[CitationOut]:
    """Resolve citation labels into displayable sources.

    Args:
        db: Database session.
        labels: Labels already filtered to chunks given to the model.

    Returns:
        One source per label whose chunk still exists, in label order.
    """
    sources = []
    for label in labels:
        parsed = parse_label(label)
        if parsed is None:
            continue
        document_id, index = parsed
        chunk = db.exec(
            select(DocumentChunk).where(
                DocumentChunk.document_id == document_id, DocumentChunk.index == index
            )
        ).first()
        document = db.get(Document, document_id)
        if chunk is None or document is None:
            continue
        sources.append(
            CitationOut(
                citation=label,
                document_id=document_id,
                document_title=document.title,
                index=index,
                text=chunk.text,
            )
        )
    return sources
