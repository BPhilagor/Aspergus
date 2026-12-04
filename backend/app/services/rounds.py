"""Rounds of a session: a student may restart a session as often as they want (SOLVE-07).

A round is delimited by attempt ids (`SessionRound.after_attempt_id`), not by
time, so ordering is exact. Every attempt of every round stays in the statistics.
"""

from itertools import pairwise
from typing import Final

from sqlmodel import Session, col, func, select

from app.models.session import Attempt, SessionRound
from app.schemas.solving import RoundScore

FIRST_ROUND_FLOOR: Final[int] = 0
"""Attempts of the first round have ids above this value."""


def round_floors(db: Session, student_id: int, session_id: int) -> list[int]:
    """List where each round of a student in a session starts.

    Args:
        db: Database session.
        student_id: Student identifier.
        session_id: Session identifier.

    Returns:
        The attempt id after which each round starts, oldest round first.
    """
    statement = (
        select(SessionRound.after_attempt_id)
        .where(SessionRound.student_id == student_id, SessionRound.session_id == session_id)
        .order_by(col(SessionRound.after_attempt_id))
    )
    return [FIRST_ROUND_FLOOR, *db.exec(statement).all()]


def current_round_floor(db: Session, student_id: int, session_id: int) -> int:
    """Return the attempt id after which the current round starts.

    Args:
        db: Database session.
        student_id: Student identifier.
        session_id: Session identifier.

    Returns:
        The floor of the latest round.
    """
    return round_floors(db, student_id, session_id)[-1]


def _answered_between(attempts: list[Attempt], low: int, high: int | None) -> list[Attempt]:
    """Select the answered attempts with an id in ``(low, high]``.

    Args:
        attempts: Attempts of a student in a session.
        low: Exclusive lower bound.
        high: Inclusive upper bound, or ``None`` for no bound.

    Returns:
        The matching answered attempts.
    """
    return [
        a
        for a in attempts
        if a.id is not None
        and a.id > low
        and (high is None or a.id <= high)
        and a.answered_at is not None
    ]


def round_scores(attempts: list[Attempt], floors: list[int]) -> list[RoundScore]:
    """Score the earlier rounds in which the student answered at least once.

    Args:
        attempts: Every attempt of the student in the session.
        floors: Start of each round, as returned by `round_floors`.

    Returns:
        One score per earlier round with answers, numbered from 1, oldest first.
    """
    rounds = [_answered_between(attempts, low, high) for low, high in pairwise(floors)]
    return [
        RoundScore(
            number=number,
            answered=len(answered),
            correct=sum(bool(a.correct) for a in answered),
        )
        for number, answered in enumerate((r for r in rounds if r), start=1)
    ]


def start_round(db: Session, student_id: int, session_id: int) -> None:
    """Start a new round after every existing attempt of the student in the session.

    Nothing happens if the current round has no answer yet, so repeated restarts
    never create empty rounds. Unanswered attempts of the previous round are kept
    (they may hold a tutor conversation) but no longer served; statistics only
    count answered ones.

    Args:
        db: Database session.
        student_id: Student identifier.
        session_id: Session identifier.
    """
    floor = current_round_floor(db, student_id, session_id)
    answered_in_round = db.exec(
        select(func.count()).where(
            Attempt.student_id == student_id,
            Attempt.session_id == session_id,
            col(Attempt.id) > floor,
            col(Attempt.answered_at).is_not(None),
        )
    ).one()
    if answered_in_round == 0:
        return
    last = db.exec(
        select(func.max(Attempt.id)).where(
            Attempt.student_id == student_id, Attempt.session_id == session_id
        )
    ).one()
    db.add(
        SessionRound(
            student_id=student_id,
            session_id=session_id,
            after_attempt_id=last or FIRST_ROUND_FLOOR,
        )
    )
    db.commit()
