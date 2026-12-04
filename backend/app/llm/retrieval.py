"""BM25 retrieval over teacher document chunks (TUT-03, D-09)."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

from rank_bm25 import BM25Plus

from app.models.document import DocumentChunk

TOKEN_PATTERN: Final[re.Pattern[str]] = re.compile(r"\w+")
MIN_TOKEN_LENGTH: Final[int] = 2
DEFAULT_TOP_K: Final[int] = 3


@dataclass(frozen=True)
class RetrievedChunk:
    """A chunk selected for a query, with its relevance score."""

    chunk: DocumentChunk
    score: float


def tokenize(text: str) -> list[str]:
    """Lower-case, strip accents and split into word tokens.

    Accents are removed so ``dénominateur`` matches ``denominateur``.

    Args:
        text: Any text.

    Returns:
        Tokens of at least `MIN_TOKEN_LENGTH` characters.
    """
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return [t for t in TOKEN_PATTERN.findall(plain) if len(t) >= MIN_TOKEN_LENGTH]


def retrieve(
    chunks: list[DocumentChunk], query: str, top_k: int = DEFAULT_TOP_K
) -> list[RetrievedChunk]:
    """Return the chunks most relevant to a query.

    Args:
        chunks: Candidate chunks (for example, every chunk of a class).
        query: Query text, such as the exercise and the student's question.
        top_k: Maximum number of chunks returned.

    Returns:
        Chunks with a positive score, best first.
    """
    query_tokens = tokenize(query)
    if not chunks or not query_tokens:
        return []
    corpus = [tokenize(chunk.text) for chunk in chunks]
    # BM25Plus keeps IDF positive even for tiny corpora (a single chunk), where
    # BM25Okapi scores everything at zero. It also gives every chunk a small
    # baseline score, so chunks sharing no token with the query are dropped.
    scores = BM25Plus(corpus).get_scores(query_tokens)
    query_set = set(query_tokens)
    ranked = sorted(
        (
            (chunk, float(score))
            for chunk, tokens, score in zip(chunks, corpus, scores, strict=True)
            if query_set.intersection(tokens)
        ),
        key=lambda pair: pair[1],
        reverse=True,
    )
    return [RetrievedChunk(chunk, score) for chunk, score in ranked[:top_k]]


def skill_words(tag: str) -> str:
    """Turn a dotted skill or misconception tag into words for a query.

    Args:
        tag: Tag such as ``fractions.common_denominator``.

    Returns:
        ``fractions common denominator``.
    """
    return tag.replace(".", " ").replace("_", " ")
