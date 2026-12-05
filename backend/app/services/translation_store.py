"""Lookups of stored translations, with no model call (TRL-01, D-66).

Serving an exercise or a session never waits for the model: it uses the stored
translation when there is one, else the original text. The model is only called
by `services.translation`, when the student opens the course.
"""

import hashlib
import json
from collections.abc import Callable

from sqlmodel import Session, select

from app.models.translation import Translation, TranslationKind
from app.models.user import Language, User, UserRole
from app.schemas.exercise import ExerciseTemplate, McqTemplate

type TemplateLocalizer = Callable[[ExerciseTemplate], ExerciseTemplate]


def source_hash(kind: TranslationKind, texts: list[str]) -> str:
    """Hash the source texts of a translation.

    Args:
        kind: What the texts are.
        texts: Source texts, in order.

    Returns:
        A SHA-256 hex digest.
    """
    payload = json.dumps([kind, texts], ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def stored_texts(
    db: Session, kind: TranslationKind, texts: list[str], language: Language
) -> list[str] | None:
    """Return the stored translation of some texts, if there is one.

    Args:
        db: Database session.
        kind: What the texts are.
        texts: Source texts, in order.
        language: Target language.

    Returns:
        The translated texts, in the same order, or `None`.
    """
    row = db.exec(
        select(Translation).where(
            Translation.kind == kind,
            Translation.source_hash == source_hash(kind, texts),
            Translation.target_language == language,
        )
    ).first()
    return list(row.texts) if row is not None and len(row.texts) == len(texts) else None


def template_texts(template: ExerciseTemplate) -> list[str]:
    """List the texts of a template a student reads: prompt, explanation, hints, options.

    Accepted answers of short-text exercises are grading data and are not listed.

    Args:
        template: Exercise template.

    Returns:
        The texts, in a fixed order.
    """
    options = [o.text for o in template.options] if isinstance(template, McqTemplate) else []
    return [template.prompt, template.explanation, *template.hints, *options]


def apply_texts(template: ExerciseTemplate, texts: list[str]) -> ExerciseTemplate:
    """Put translated texts in a copy of a template, in the order of `template_texts`.

    Args:
        template: Original template.
        texts: Translated texts.

    Returns:
        The translated copy; values, solution and grading are unchanged.
    """
    prompt, explanation, *rest = texts
    hints, option_texts = rest[: len(template.hints)], rest[len(template.hints) :]
    update: dict[str, object] = {"prompt": prompt, "explanation": explanation, "hints": hints}
    if isinstance(template, McqTemplate):
        update["options"] = [
            option.model_copy(update={"text": text})
            for option, text in zip(template.options, option_texts, strict=True)
        ]
    return template.model_copy(update=update)


def needs_translation(user: User, source: Language) -> bool:
    """Whether a user reads content of this language translated: students in another language.

    Args:
        user: Current user.
        source: Language of the content.

    Returns:
        `True` when the content should be shown translated.
    """
    return user.role == UserRole.STUDENT and user.language != source


def template_localizer(db: Session, user: User) -> TemplateLocalizer:
    """Build the function that shows a template in the user's language, when stored.

    Args:
        db: Database session.
        user: Current user.

    Returns:
        A function returning the translated template, or the original one.
    """

    def localize(template: ExerciseTemplate) -> ExerciseTemplate:
        if not needs_translation(user, template.language):
            return template
        texts = stored_texts(db, TranslationKind.EXERCISE, template_texts(template), user.language)
        return apply_texts(template, texts) if texts is not None else template

    return localize


def keep_original(template: ExerciseTemplate) -> ExerciseTemplate:
    """The localizer of views that show the original text, such as the teacher's.

    Args:
        template: Exercise template.

    Returns:
        The same template.
    """
    return template
