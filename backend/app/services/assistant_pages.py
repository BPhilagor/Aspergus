"""What the assistant reads on a page: the data the user sees there (AST-02, AST-03).

Every builder goes through the regular services, so the assistant sees exactly
what the user may see. Student views never contain solutions.
"""

from collections.abc import Callable
from typing import Final

from sqlmodel import Session

from app.models.user import User, UserRole
from app.schemas.stats import SessionStatus
from app.services import classes as class_service
from app.services import documents as document_service
from app.services import sessions as session_service
from app.services.exceptions import NotFoundError
from app.services.progress import session_progress
from app.services.remediation import get_remediation, list_remediations, reviewable_skills
from app.services.site_map import RouteName, match_route, page_path
from app.services.skill_targets import list_skill_targets
from app.services.solving import session_overview
from app.services.stats import class_stats

type PageData = dict[str, object]
type PageBuilder = Callable[[Session, User, int | None], PageData]

MAX_LISTED_MISCONCEPTIONS: Final[int] = 5


def _required_id(resource_id: int | None) -> int:
    """Return the identifier of a page that needs one.

    Args:
        resource_id: Identifier read from the path.

    Returns:
        The identifier.

    Raises:
        NotFoundError: If the path had none.
    """
    if resource_id is None:
        raise NotFoundError("Page not found")
    return resource_id


def _classes_page(db: Session, user: User, _: int | None) -> PageData:
    """List the user's classes with their sessions, so no extra read is needed to find one."""
    return {
        "classes": [
            {
                "id": classroom.id,
                "name": classroom.name,
                "path": page_path(RouteName.CLASS_DETAIL, classroom.id),
                **({"join_code": classroom.join_code} if user.role == UserRole.TEACHER else {}),
                "sessions": _session_summaries(db, user, classroom.id),
            }
            for classroom in class_service.list_classes(db, user)
            if classroom.id is not None
        ]
    }


def _session_summaries(db: Session, user: User, class_id: int) -> list[PageData]:
    """Title, status and paths of the sessions of a class, as the user sees them."""
    summaries: list[PageData] = []
    for session in session_service.list_sessions(db, user, class_id):
        out = session_service.to_session_out(db, session, user)
        summary: PageData = {"id": out.id, "title": out.title, "status": out.status}
        summaries.append(summary | _session_links(db, user, session.id))
    return summaries


def _session_links(db: Session, user: User, session_id: int | None) -> PageData:
    """Paths where the user works on a session: the editor, or the session page and player.

    A student also gets what they can review there, so one page holds what the
    assistant needs to start or resume a review (D-64).
    """
    if user.role == UserRole.TEACHER:
        return {"path": page_path(RouteName.SESSION_EDITOR, session_id)}
    links: PageData = {
        "path": page_path(RouteName.SESSION_DETAIL, session_id),
        "player_path": page_path(RouteName.SESSION_PLAYER, session_id),
    }
    if session_id is None or user.id is None:
        return links
    return links | _review_state(db, user, user.id, session_id)


def _review_state(db: Session, student: User, student_id: int, session_id: int) -> PageData:
    """Skills a student may review in a session, and the player of an unfinished review."""
    progress = session_progress(db, student, session_id)
    state: PageData = {"skills_to_review": sorted(reviewable_skills(progress.skills))}
    review_id = open_review_session(db, student, student_id, session_id)
    if review_id is not None:
        state["open_review_player_path"] = page_path(RouteName.SESSION_PLAYER, review_id)
    return state


def open_review_session(db: Session, student: User, student_id: int, session_id: int) -> int | None:
    """The latest review of a session the student has not finished yet.

    Args:
        db: Database session.
        student: The student.
        student_id: Their identifier.
        session_id: Class session the reviews come from.

    Returns:
        The private session of that review, or `None` when every review is done.
    """
    for review in list_remediations(db, student, session_id):
        status = session_service.student_session_status(db, student_id, review.session_id)
        if status != SessionStatus.DONE:
            return review.session_id
    return None


def _class_page(db: Session, user: User, resource_id: int | None) -> PageData:
    """Describe a class, its sessions and, for its teacher, its students."""
    class_id = _required_id(resource_id)
    classroom = class_service.get_class_for_user(db, user, class_id)
    sessions = [
        session_service.to_session_out(db, session, user).model_dump(
            mode="json", exclude={"class_id", "description"}, exclude_none=True
        )
        | _session_links(db, user, session.id)
        for session in session_service.list_sessions(db, user, class_id)
    ]
    data: PageData = {"class": {"id": classroom.id, "name": classroom.name}, "sessions": sessions}
    if user.role == UserRole.TEACHER:
        data["join_code"] = classroom.join_code
        data["students"] = [s.display_name for s in class_service.list_students(db, user, class_id)]
        data["dashboard_path"] = page_path(RouteName.CLASS_DASHBOARD, class_id)
    return data


def _dashboard_page(db: Session, user: User, resource_id: int | None) -> PageData:
    """Summarize the class dashboard of a teacher."""
    stats = class_stats(db, user, _required_id(resource_id))
    return {
        "session_id": stats.session_id,
        "answered": stats.answered,
        "skills": [
            {"skill": s.skill, "mastery": round(s.mastery, 2), "level": s.level}
            for s in stats.skills
        ],
        "weak_skills": stats.weak_skills,
        "students": [
            {
                "name": student.display_name,
                "answered": student.answered,
                "mastery": {s.skill: round(s.mastery, 2) for s in student.skills},
            }
            for student in stats.students
        ],
        "misconceptions": [
            {"misconception": m.misconception, "skill": m.skill, "count": m.count}
            for m in stats.misconceptions[:MAX_LISTED_MISCONCEPTIONS]
        ],
    }


def _documents(db: Session, user: User, session_id: int) -> list[object]:
    """Titles of the course documents of a session."""
    return [
        {"id": d.id, "title": d.title, "chunks": d.chunk_count}
        for d in document_service.list_documents(db, user, session_id)
    ]


def _session_info(db: Session, user: User, session_id: int) -> PageData:
    """Title, language and size of a session the user can see."""
    session = session_service.get_visible_session(db, user, session_id)
    out = session_service.to_session_out(db, session, user)
    return out.model_dump(mode="json", exclude={"description"}, exclude_none=True)


def _editor_page(db: Session, user: User, resource_id: int | None) -> PageData:
    """Describe a session to its teacher: exercises, required attempts and documents."""
    session_id = _required_id(resource_id)
    exercises = session_service.list_exercises(db, user, session_id)
    return {
        "session": _session_info(db, user, session_id),
        "exercises": [
            {
                "id": e.id,
                "skill": e.template.skill,
                "type": e.template.type,
                "difficulty": e.template.difficulty,
                "prompt": e.template.prompt,
                "validated": e.validated,
            }
            for e in map(session_service.to_exercise_out, exercises)
        ],
        "skill_targets": [t.model_dump() for t in list_skill_targets(db, user, session_id)],
        "documents": _documents(db, user, session_id),
    }


def _session_page(db: Session, user: User, resource_id: int | None) -> PageData:
    """Describe a session: to a student, their progress; to a teacher, the editor view."""
    session_id = _required_id(resource_id)
    if user.role == UserRole.TEACHER:
        return _editor_page(db, user, session_id)
    progress = session_progress(db, user, session_id)
    return {
        "session": _session_info(db, user, session_id),
        "status": progress.status,
        "skills": [
            {
                "skill": s.skill,
                "mastery": round(s.mastery, 2),
                "level": s.level,
                "attempts": s.attempts,
                "required": s.required,
            }
            for s in progress.skills
        ],
        "documents": _documents(db, user, session_id),
        "reviews": [
            {
                "skills": r.skills,
                "status": session_service.student_session_status(db, user.id, r.session_id)
                if user.id is not None
                else None,
                "path": page_path(RouteName.REVIEW, r.id),
                "player_path": page_path(RouteName.SESSION_PLAYER, r.session_id),
            }
            for r in list_remediations(db, user, session_id)
        ],
    } | _session_links(db, user, session_id)


def _player_page(db: Session, user: User, resource_id: int | None) -> PageData:
    """Describe the exercise player of a session: where the student stands."""
    session_id = _required_id(resource_id)
    overview = session_overview(db, user, session_id)
    return {
        "session": _session_info(db, user, session_id),
        "answered": overview.answered,
        "correct": overview.correct,
        "total": overview.total,
        "round": overview.round_number,
    }


def _review_page(db: Session, user: User, resource_id: int | None) -> PageData:
    """Describe a review: its skills, reminder and source session."""
    review = get_remediation(db, user, _required_id(resource_id))
    return {
        "skills": review.skills,
        "reminder": review.reminder,
        "exercise_count": review.exercise_count,
        "player_path": page_path(RouteName.SESSION_PLAYER, review.session_id),
        "source_session_path": page_path(RouteName.SESSION_DETAIL, review.source_session_id),
    }


PAGE_BUILDERS: Final[dict[RouteName, PageBuilder]] = {
    RouteName.CLASSES: _classes_page,
    RouteName.CLASS_DETAIL: _class_page,
    RouteName.CLASS_DASHBOARD: _dashboard_page,
    RouteName.SESSION_DETAIL: _session_page,
    RouteName.SESSION_EDITOR: _editor_page,
    RouteName.SESSION_PLAYER: _player_page,
    RouteName.REVIEW: _review_page,
}


def read_page(db: Session, user: User, path: str) -> PageData:
    """Return the data the user sees on a page.

    Args:
        db: Database session.
        user: Current user; the regular access rules apply.
        path: Page path, for example ``/sessions/3``.

    Returns:
        The page name, its path and its data.

    Raises:
        NotFoundError: If the path is not a page, or the resource does not exist.
        PermissionDeniedError: If the user may not see it.
    """
    match = match_route(path)
    if match is None:
        raise NotFoundError("Page not found")
    data = PAGE_BUILDERS[match.name](db, user, match.resource_id)
    return {"page": match.name, "path": path, **data}


def session_of_page(path: str) -> int | None:
    """Return the session a page is about, to search its course documents.

    Args:
        path: Page path.

    Returns:
        The session identifier, or `None` for pages that are not about one session.
    """
    match = match_route(path)
    session_pages = {RouteName.SESSION_DETAIL, RouteName.SESSION_EDITOR, RouteName.SESSION_PLAYER}
    return match.resource_id if match and match.name in session_pages else None
