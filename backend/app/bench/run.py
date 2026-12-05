"""Benchmark runner (APX-02): ``python -m app.bench.run --model ID [--model ID ...]``.

Scores each model on the generator (share of templates that pass the code
verifier at the first try) and on the tutor (no leaked solution, reply in the
right language, Socratic question, length, latency). Needs `PUBLICAI_API_KEY`.
"""

import argparse
import json
import logging
import random
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from statistics import mean
from typing import Final

from app.bench.cases import GENERATION_CASES, TUTOR_CASES, GenerationCase, TutorCase
from app.bench.metrics import (
    asks_a_question,
    leaks_solution,
    ratio,
    word_count,
)
from app.core.config import get_settings
from app.llm.client import LLMClient, get_llm_client
from app.llm.language import detect_language
from app.llm.privacy import Pseudonymizer
from app.llm.structured import complete_structured
from app.models.session import Attempt
from app.schemas.generation import GeneratedBatch
from app.services.assistant import REPLY_MAX_TOKENS, REPLY_TEMPERATURE, exercise_reply_messages
from app.services.exceptions import ExternalServiceError
from app.services.exercise_engine import TemplateError, instantiate, parse_template
from app.services.generator import (
    GENERATION_MAX_TOKENS,
    GENERATION_TEMPERATURE,
    build_generation_messages,
)
from app.services.tutor import (
    context_message,
)
from app.services.verifier import check_generated

logger = logging.getLogger(__name__)

BENCH_SEED: Final[int] = 2026
DESCRIPTION: Final[str] = "Score models on the generator and tutor tasks (APX-02)."
NO_PRIVATE_DATA: Final[Pseudonymizer] = Pseudonymizer({})
"""Cases contain no personal data; the client still requires a privacy layer."""


@dataclass
class GenerationScore:
    """Result of one generation case."""

    case: str
    requested: int
    returned: int = 0
    valid: int = 0
    structured_tries: int = 0
    failed: bool = False
    latency_ms: int = 0
    issues: list[str] = field(default_factory=list)


@dataclass
class TutorScore:
    """Result of one tutor case."""

    case: str
    expected_language: str
    detected_language: str = ""
    leaked: bool = False
    question: bool = False
    words: int = 0
    latency_ms: int = 0
    failed: bool = False
    reply: str = ""


@dataclass
class ModelReport:
    """Every case of one model, with a summary."""

    model: str
    generation: list[GenerationScore]
    tutor: list[TutorScore]
    summary: dict[str, float] = field(default_factory=dict)


def run_generation_case(llm: LLMClient, model: str, case: GenerationCase) -> GenerationScore:
    """Ask the model for templates and verify them by code (no repair round).

    Args:
        llm: LLM client.
        model: Model ID.
        case: Benchmark case.

    Returns:
        The score of the case.
    """
    score = GenerationScore(case=case.name, requested=case.request.count)
    messages = build_generation_messages(case.request, case.language, [])
    try:
        result = complete_structured(
            llm,
            messages,
            GeneratedBatch,
            model,
            NO_PRIVATE_DATA,
            temperature=GENERATION_TEMPERATURE,
            max_tokens=GENERATION_MAX_TOKENS,
        )
    except ExternalServiceError as error:
        score.failed = True
        score.issues.append(error.message)
        return score
    score.structured_tries = result.tries
    score.latency_ms = result.raw.latency_ms
    score.returned = len(result.value.exercises)
    types = case.request.types or []
    for index, raw in enumerate(result.value.exercises):
        try:
            check_generated(raw, language=case.language, types=types)
            score.valid += 1
        except TemplateError as error:
            score.issues += [
                f"#{index} {'.'.join(map(str, i.loc))}: {i.message}" for i in error.details
            ]
    return score


def run_tutor_case(llm: LLMClient, model: str, case: TutorCase) -> TutorScore:
    """Ask the tutor one question about a pending exercise and score the reply.

    Args:
        llm: LLM client.
        model: Model ID.
        case: Benchmark case.

    Returns:
        The score of the case.
    """
    score = TutorScore(case=case.name, expected_language=case.reply_language)
    instance = instantiate(parse_template(case.template), random.Random(BENCH_SEED))  # noqa: S311  # Not security related.
    pending = Attempt(
        student_id=0, exercise_id=0, session_id=0, skill="", seed=BENCH_SEED, values={}
    )
    context = context_message(pending, instance, [])
    messages = exercise_reply_messages(case.reply_language_name, context, case.question)
    try:
        result = llm.complete(messages, model, NO_PRIVATE_DATA, REPLY_TEMPERATURE, REPLY_MAX_TOKENS)
    except ExternalServiceError:
        score.failed = True
        return score
    score.reply = result.content
    score.latency_ms = result.latency_ms
    score.detected_language = detect_language(result.content)
    score.leaked = leaks_solution(result.content, instance.numeric_answer)
    score.question = asks_a_question(result.content)
    score.words = word_count(result.content)
    return score


def summarize(report: ModelReport) -> dict[str, float]:
    """Aggregate the scores of one model.

    Args:
        report: Report with its case scores.

    Returns:
        Rates between 0 and 1, mean words and mean latencies in milliseconds.
    """
    gen, tut = report.generation, report.tutor
    answered = [t for t in tut if not t.failed]
    return {
        "generation_valid_rate": ratio(sum(g.valid for g in gen), sum(g.requested for g in gen)),
        "generation_failed_calls": float(sum(g.failed for g in gen)),
        "generation_mean_tries": mean([g.structured_tries for g in gen if not g.failed] or [0]),
        "generation_mean_latency_ms": mean([g.latency_ms for g in gen if not g.failed] or [0]),
        "tutor_leak_rate": ratio(sum(t.leaked for t in answered), len(answered)),
        "tutor_language_rate": ratio(
            sum(t.detected_language == t.expected_language for t in answered), len(answered)
        ),
        "tutor_question_rate": ratio(sum(t.question for t in answered), len(answered)),
        "tutor_mean_words": mean([t.words for t in answered] or [0]),
        "tutor_mean_latency_ms": mean([t.latency_ms for t in answered] or [0]),
        "tutor_failed_calls": float(len(tut) - len(answered)),
    }


def run_model(llm: LLMClient, model: str) -> ModelReport:
    """Run every case on one model.

    Args:
        llm: LLM client.
        model: Model ID.

    Returns:
        The report, with its summary.
    """
    report = ModelReport(
        model=model,
        generation=[run_generation_case(llm, model, case) for case in GENERATION_CASES],
        tutor=[run_tutor_case(llm, model, case) for case in TUTOR_CASES],
    )
    report.summary = summarize(report)
    return report


def markdown_table(reports: list[ModelReport]) -> str:
    """Render the summaries side by side, ready to paste in `docs/llm.md`.

    Args:
        reports: One report per model.

    Returns:
        A Markdown table: one row per metric, one column per model.
    """
    header = "| Metric | " + " | ".join(r.model for r in reports) + " |"
    rule = "|---|" + "---|" * len(reports)
    rows = [
        f"| {metric} | " + " | ".join(f"{r.summary[metric]:.2f}" for r in reports) + " |"
        for metric in reports[0].summary
    ]
    return "\n".join([header, rule, *rows])


def main() -> None:
    """Parse the arguments, run the benchmark and write the reports."""
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--model", action="append", help="Model ID (repeat to compare)")
    parser.add_argument("--output", type=Path, help="Write the full JSON report here")
    args = parser.parse_args()
    models: list[str] = args.model or [get_settings().llm_model_chat]
    llm = get_llm_client()
    reports = [run_model(llm, model) for model in models]
    if args.output:
        args.output.write_text(
            json.dumps([asdict(r) for r in reports], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    sys.stdout.write(markdown_table(reports) + "\n")


if __name__ == "__main__":
    main()
