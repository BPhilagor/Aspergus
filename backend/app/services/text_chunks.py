"""Pure helpers: extract text from uploads and split it into chunks (DOC-03)."""

import io
import re
from typing import Final

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.models.document import DocumentKind
from app.services.exceptions import InvalidInputError

PDF_MAGIC: Final[bytes] = b"%PDF-"
MIN_CHUNK_CHARS: Final[int] = 200
MAX_CHUNK_CHARS: Final[int] = 1200
PARAGRAPH_SPLIT: Final[re.Pattern[str]] = re.compile(r"\n\s*\n")
SENTENCE_SPLIT: Final[re.Pattern[str]] = re.compile(r"(?<=[.!?])\s+")
EXTENSIONS: Final[dict[str, DocumentKind]] = {
    ".pdf": DocumentKind.PDF,
    ".md": DocumentKind.MARKDOWN,
    ".markdown": DocumentKind.MARKDOWN,
    ".txt": DocumentKind.TEXT,
}


def detect_kind(filename: str, data: bytes) -> DocumentKind:
    """Decide the document kind from its extension, checked against its content.

    Args:
        filename: Uploaded file name (untrusted).
        data: File content.

    Returns:
        The document kind.

    Raises:
        InvalidInputError: If the extension is not accepted or the content
            does not match it.
    """
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    kind = EXTENSIONS.get(suffix)
    if kind is None:
        raise InvalidInputError("Only PDF, Markdown and text files are accepted")
    if (kind == DocumentKind.PDF) != data.startswith(PDF_MAGIC):
        raise InvalidInputError("The file content does not match its extension")
    return kind


def extract_text(kind: DocumentKind, data: bytes) -> str:
    """Extract the plain text of a document.

    Args:
        kind: Validated document kind.
        data: File content.

    Returns:
        The text; PDF pages are separated by blank lines.

    Raises:
        InvalidInputError: If the file cannot be read or contains no text.
    """
    if kind == DocumentKind.PDF:
        try:
            pages = PdfReader(io.BytesIO(data)).pages
            text = "\n\n".join(page.extract_text() or "" for page in pages)
        except (PdfReadError, ValueError, OSError) as error:
            raise InvalidInputError("The PDF file cannot be read") from error
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise InvalidInputError("Text files must be UTF-8 encoded") from error
    if not text.strip():
        raise InvalidInputError("The document contains no extractable text")
    return text


def _split_long(paragraph: str) -> list[str]:
    """Split a paragraph longer than `MAX_CHUNK_CHARS` on sentence boundaries.

    Args:
        paragraph: One paragraph.

    Returns:
        Pieces no longer than `MAX_CHUNK_CHARS` (a single huge sentence is cut).
    """
    pieces: list[str] = []
    current = ""
    for raw_sentence in SENTENCE_SPLIT.split(paragraph):
        sentence = raw_sentence
        while len(sentence) > MAX_CHUNK_CHARS:
            pieces.append(sentence[:MAX_CHUNK_CHARS])
            sentence = sentence[MAX_CHUNK_CHARS:]
        if current and len(current) + len(sentence) + 1 > MAX_CHUNK_CHARS:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    return [*pieces, current] if current else pieces


def chunk_text(text: str) -> list[str]:
    """Split text into paragraph-sized chunks for retrieval and citation.

    Short paragraphs are merged until `MIN_CHUNK_CHARS`; long ones are split.

    Args:
        text: Document text.

    Returns:
        Non-empty chunks, in document order.
    """
    paragraphs = [" ".join(p.split()) for p in PARAGRAPH_SPLIT.split(text)]
    pieces = [piece for p in paragraphs if p for piece in _split_long(p)]
    chunks: list[str] = []
    for piece in pieces:
        if (
            chunks
            and len(chunks[-1]) < MIN_CHUNK_CHARS
            and len(chunks[-1]) + len(piece) < MAX_CHUNK_CHARS
        ):
            chunks[-1] = f"{chunks[-1]}\n{piece}"
        else:
            chunks.append(piece)
    return chunks
