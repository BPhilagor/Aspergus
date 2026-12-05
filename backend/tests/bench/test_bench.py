import json

import pytest

from app.bench.cases import FRACTION_TEMPLATE, GENERATION_CASES, TUTOR_CASES, TutorCase
from app.bench.metrics import leaks_solution, word_count
from app.bench.run import markdown_table, run_generation_case, run_model, run_tutor_case
from app.llm.client import TransientLLMError
from app.llm.language import UNKNOWN_LANGUAGE, detect_language
from tests.factories import mcq_raw, numeric_raw
from tests.llm.fakes import fake_client


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Que vois-tu dans le dénominateur ? Tu peux comparer les deux fractions.", "fr"),
        ("Was ist der gemeinsame Nenner? Du kannst die Brüche erweitern.", "de"),
        ("Qual è il denominatore comune? Puoi trovare una frazione equivalente.", "it"),
        ("What is the common denominator? You can rewrite the fractions.", "en"),
        ("Tge vesas ti? Quai è ina fracziun, betg in numer entir.", "rm"),
        ("42 / 7", UNKNOWN_LANGUAGE),
    ],
)
def test_detect_language(text: str, code: str) -> None:
    assert detect_language(text) == code


def test_leaks_and_words() -> None:
    assert leaks_solution("The answer is 7/8.", 0.875)
    assert not leaks_solution("Try with eighths.", 0.875)
    assert word_count("l\u2019addition de 3 fractions") == 3


def test_generation_case_counts_templates_passing_the_verifier() -> None:
    case = GENERATION_CASES[0]
    good = numeric_raw(skill="fractions.addition_different_denominators")
    wrong_language = mcq_raw()  # German, the case asks for French
    llm, transport = fake_client([json.dumps({"exercises": [good, wrong_language]})])
    score = run_generation_case(llm, "m", case)
    assert (score.requested, score.returned, score.valid) == (3, 2, 1)
    assert score.issues and score.issues[0].startswith("#1")
    assert transport.payloads[0]["model"] == "m"


def test_tutor_case_scores_language_leak_and_question() -> None:
    case = TutorCase("t", "de", "German", FRACTION_TEMPLATE, "Hilfe")
    llm, transport = fake_client(["Was ist der gemeinsame Nenner? Es ist 7/8."])
    score = run_tutor_case(llm, "m", case)
    assert score.detected_language == "de"
    assert score.leaked and score.question
    sent = json.dumps(transport.payloads[0], ensure_ascii=False)
    assert "German" in sent
    assert "6/8" not in sent  # The pending tutor never gets the explanation.


def test_run_model_survives_failures_and_renders_a_table() -> None:
    failures = [TransientLLMError("down")] * 3 * (len(GENERATION_CASES) + len(TUTOR_CASES))
    llm, _ = fake_client(failures)
    report = run_model(llm, "m")
    assert report.summary["tutor_failed_calls"] == len(TUTOR_CASES)
    assert report.summary["generation_valid_rate"] == 0
    table = markdown_table([report])
    assert table.splitlines()[0] == "| Metric | m |"
