from app.llm.retrieval import retrieve, tokenize
from app.models.document import DocumentChunk


def chunk(index: int, text: str) -> DocumentChunk:
    return DocumentChunk(id=index, document_id=1, index=index, text=text)


def test_tokenize_folds_case_and_accents() -> None:
    assert tokenize("Le DÉNOMINATEUR, c'est 3!") == ["le", "denominateur", "est"]


def test_retrieve_ranks_relevant_chunks_first_and_drops_irrelevant() -> None:
    chunks = [
        chunk(0, "Les angles d'un triangle font 180 degrés."),
        chunk(1, "Pour additionner deux fractions, on cherche un dénominateur commun."),
        chunk(2, "Un dénominateur plus grand donne des parts plus petites."),
    ]
    results = retrieve(chunks, "additionner des fractions denominateur", top_k=2)
    assert results[0].chunk.index == 1
    assert all(r.chunk.index != 0 for r in results)


def test_retrieve_handles_empty_inputs() -> None:
    assert retrieve([], "fractions") == []
    assert retrieve([chunk(0, "fractions")], "!!") == []


def test_retrieve_works_with_a_single_chunk() -> None:
    results = retrieve([chunk(0, "Additionner des fractions")], "fractions")
    assert [r.chunk.index for r in results] == [0]
