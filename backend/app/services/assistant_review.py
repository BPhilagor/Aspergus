"""Code guard of the assistant's review actions (D-64).

The planner sometimes opens a session, or starts a new review, when the student
asks for a review that is already under way. When the request is about a review
and the actions target a session with an unfinished review, the actions are
replaced by opening that review.
"""

import logging
import re
from typing import Final

from sqlmodel import Session

from app.models.user import User, UserRole
from app.schemas.assistant import AssistantAction, FillFormAction, NavigateAction
from app.services.assistant_pages import open_review_session
from app.services.exceptions import DomainError
from app.services.site_map import RouteName, match_route, page_path

logger = logging.getLogger(__name__)

REVIEW_FORM_ID: Final[str] = "review_gaps"
"""Shared form that starts a review, as in the frontend catalog."""
REVIEW_REQUEST: Final[re.Pattern[str]] = re.compile(
    r"r[ée]vis|revoir|review|wiederhol|ripass|ripet", re.IGNORECASE
)
"""Words of a review request in French, English, German and Italian."""
SESSION_PAGES: Final[frozenset[RouteName]] = frozenset(
    {RouteName.SESSION_DETAIL, RouteName.SESSION_PLAYER}
)


def targeted_session(actions: list[AssistantAction], current_path: str) -> int | None:
    """The session the actions are about: opened, or whose review form is filled.

    Args:
        actions: Checked actions.
        current_path: Page the user is on.

    Returns:
        The session identifier, or `None` when the actions are not about one.
    """
    paths = [a.path for a in actions if isinstance(a, NavigateAction)]
    if any(isinstance(a, FillFormAction) and a.form == REVIEW_FORM_ID for a in actions):
        paths.append(current_path)
    for path in paths:
        match = match_route(path)
        if match is not None and match.name in SESSION_PAGES:
            return match.resource_id
    return None


def resume_open_review(
    db: Session, user: User, message: str, current_path: str, actions: list[AssistantAction]
) -> list[AssistantAction]:
    """Open the unfinished review instead, when a student asks for a review.

    Args:
        db: Database session.
        user: Current user.
        message: The user's message.
        current_path: Page the user is on.
        actions: Checked actions.

    Returns:
        The actions to run, unchanged when the targeted session is not visible.
    """
    if user.role != UserRole.STUDENT or user.id is None or not REVIEW_REQUEST.search(message):
        return actions
    session_id = targeted_session(actions, current_path)
    if session_id is None:
        return actions
    try:
        review_id = open_review_session(db, user, user.id, session_id)
    except DomainError:
        return actions
    if review_id is None or review_id == session_id:
        return actions
    logger.info("Assistant resumes the open review session %s", review_id)
    return [NavigateAction(path=page_path(RouteName.SESSION_PLAYER, review_id))]
