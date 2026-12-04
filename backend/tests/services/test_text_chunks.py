import pytest

from app.models.document import DocumentKind
from app.services.exceptions import InvalidInputError
from app.services.text_chunks import (
    MAX_CHUNK_CHARS,
    MIN_CHUNK_CHARS,
    chunk_text,
    detect_kind,
    extract_text,
)
from tests.pdf_factory import make_pdf


def test_detect_kind_checks_extension_against_content() -> None:
    assert detect_kind("cours.PDF", make_pdf("x")) == DocumentKind.PDF
    assert detect_kind("notes.md", b"# Title") == DocumentKind.MARKDOWN
    with pytest.raises(InvalidInputError):
        detect_kind("evil.exe", b"MZ")
    with pytest.raises(InvalidInputError):
        detect_kind("fake.pdf", b"not a pdf")
    with pytest.raises(InvalidInputError):
        detect_kind("disguised.txt", make_pdf("x"))


def test_extract_text_reads_pdf_and_utf8() -> None:
    assert "Fractions" in extract_text(DocumentKind.PDF, make_pdf("Fractions et denominateurs"))
    assert extract_text(DocumentKind.TEXT, "Dénominateur".encode()) == "Dénominateur"


def test_extract_text_rejects_bad_content() -> None:
    with pytest.raises(InvalidInputError):
        extract_text(DocumentKind.TEXT, b"\xff\xfe\xfa")
    with pytest.raises(InvalidInputError):
        extract_text(DocumentKind.TEXT, b"   \n ")
    with pytest.raises(InvalidInputError):
        extract_text(DocumentKind.PDF, b"%PDF-1.4 broken")


def test_chunk_text_merges_short_paragraphs_and_splits_long_ones() -> None:
    short = "Une fraction a un numérateur."
    long_sentence = "Le dénominateur indique en combien de parts on coupe. " * 40
    chunks = chunk_text(f"{short}\n\n{short}\n\n\n{long_sentence}")
    assert chunks[0].count(short) == 2
    assert all(len(c) <= MAX_CHUNK_CHARS + MIN_CHUNK_CHARS for c in chunks)
    assert len(chunks) > 2
    assert "".join(chunks).count("dénominateur") == 40


def test_chunk_text_cuts_a_single_huge_sentence() -> None:
    chunks = chunk_text("a" * (MAX_CHUNK_CHARS * 2 + 10))
    assert [len(c) for c in chunks] == [MAX_CHUNK_CHARS, MAX_CHUNK_CHARS, 10]
