"""Pages of the web application the assistant can read and open (AST-02).

Mirrors `ROUTES` in `frontend/src/lib/constants.ts`.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from app.models.user import UserRole


class RouteName(StrEnum):
    """Pages of the application, after login."""

    CLASSES = "classes"
    CLASS_DETAIL = "class_detail"
    CLASS_DASHBOARD = "class_dashboard"
    SESSION_DETAIL = "session_detail"
    SESSION_EDITOR = "session_editor"
    SESSION_PLAYER = "session_player"
    REVIEW = "review"


ROUTE_TEMPLATES: Final[dict[RouteName, str]] = {
    RouteName.CLASSES: "/classes",
    RouteName.CLASS_DETAIL: "/classes/{id}",
    RouteName.CLASS_DASHBOARD: "/classes/{id}/dashboard",
    RouteName.SESSION_DETAIL: "/sessions/{id}",
    RouteName.SESSION_EDITOR: "/sessions/{id}/edit",
    RouteName.SESSION_PLAYER: "/sessions/{id}/play",
    RouteName.REVIEW: "/reviews/{id}",
}
"""Path template of each page; `{id}` is the class, session or review identifier."""

PAGE_DESCRIPTIONS: Final[dict[RouteName, str]] = {
    RouteName.CLASSES: "the user's classes; teachers create classes, students join one with a code",
    RouteName.CLASS_DETAIL: "a class: its sessions (with filters), and for its teacher the "
    "students, the join code and the form creating a session",
    RouteName.CLASS_DASHBOARD: "the teacher's dashboard of a class: mastery per skill and "
    "student, weak skills, misconceptions",
    RouteName.SESSION_DETAIL: "a student's session page: progress per skill, chart, "
    "'review my gaps' form and course documents",
    RouteName.SESSION_EDITOR: "the teacher's session editor: exercises, exercise generator "
    "form, attempts required per skill form, course documents",
    RouteName.SESSION_PLAYER: "the exercise player of a session: opening it starts or resumes "
    "the exercises, one at a time",
    RouteName.REVIEW: "a review session of a student: skills and reminder",
}
"""What each page shows, for the planner."""

ROLE_PAGES: Final[dict[UserRole, tuple[RouteName, ...]]] = {
    UserRole.TEACHER: (
        RouteName.CLASSES,
        RouteName.CLASS_DETAIL,
        RouteName.CLASS_DASHBOARD,
        RouteName.SESSION_EDITOR,
    ),
    UserRole.STUDENT: (
        RouteName.CLASSES,
        RouteName.CLASS_DETAIL,
        RouteName.SESSION_DETAIL,
        RouteName.SESSION_PLAYER,
        RouteName.REVIEW,
    ),
}
"""Pages each role works with."""

ID_PLACEHOLDER: Final[str] = "{id}"
ID_GROUP: Final[str] = r"(\d+)"
TRAILING_SLASH: Final[str] = "/"


@dataclass(frozen=True)
class RouteMatch:
    """A recognized path."""

    name: RouteName
    resource_id: int | None


def _pattern(template: str) -> re.Pattern[str]:
    """Compile a path template into a full-match pattern.

    Args:
        template: Template such as ``/classes/{id}``.

    Returns:
        The compiled pattern, capturing the identifier.
    """
    return re.compile(re.escape(template).replace(re.escape(ID_PLACEHOLDER), ID_GROUP))


ROUTE_PATTERNS: Final[dict[RouteName, re.Pattern[str]]] = {
    name: _pattern(template) for name, template in ROUTE_TEMPLATES.items()
}


def match_route(path: str) -> RouteMatch | None:
    """Recognize a page path, ignoring a query string and a trailing slash.

    Args:
        path: Path such as ``/sessions/3/edit``.

    Returns:
        The page and its identifier, or `None` for an unknown path.
    """
    clean = path.split("?", 1)[0].split("#", 1)[0]
    if clean != TRAILING_SLASH:
        clean = clean.rstrip(TRAILING_SLASH)
    for name, pattern in ROUTE_PATTERNS.items():
        match = pattern.fullmatch(clean)
        if match:
            return RouteMatch(name, int(match.group(1)) if match.groups() else None)
    return None


def page_path(name: RouteName, resource_id: int | None = None) -> str:
    """Build the path of a page.

    Args:
        name: Page.
        resource_id: Class, session or review identifier, for pages that have one.

    Returns:
        The path.
    """
    return ROUTE_TEMPLATES[name].replace(ID_PLACEHOLDER, str(resource_id))
