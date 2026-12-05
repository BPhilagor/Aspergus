"""Request, response and planner schemas of the global assistant (AST-01..AST-06)."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from app.llm.client import ChatMessage
from app.models.assistant import MAX_MESSAGE_LENGTH, MAX_PAGE_PATH_LENGTH
from app.schemas.citation import CitationOut

MAX_FORMS: Final[int] = 12
MAX_FORM_FIELDS: Final[int] = 30
MAX_FIELD_OPTIONS: Final[int] = 50
MAX_DESCRIPTION_LENGTH: Final[int] = 300
MAX_ACTIONS: Final[int] = 4
MAX_QUERY_LENGTH: Final[int] = 200
FORM_ID_PATTERN: Final[str] = r"^[a-z][a-z_]{0,39}$"


class FieldKind(StrEnum):
    """Kind of a shared form field, which decides how a filled value is checked."""

    TEXT = "text"
    TEXTAREA = "textarea"
    NUMBER = "number"
    SELECT = "select"
    MULTISELECT = "multiselect"
    BOOLEAN = "boolean"
    NUMBER_MAP = "number_map"
    """Numbers keyed by one of `options`, for example attempts required per skill."""


class FormFieldSpec(BaseModel):
    """A field of a shared form, as described to the model."""

    name: str = Field(min_length=1, max_length=MAX_DESCRIPTION_LENGTH)
    kind: FieldKind
    description: str = Field(default="", max_length=MAX_DESCRIPTION_LENGTH)
    options: list[str] = Field(default_factory=list, max_length=MAX_FIELD_OPTIONS)
    minimum: float | None = None
    maximum: float | None = None
    value: JsonValue = None


class SharedFormSpec(BaseModel):
    """A form the user and the assistant both fill (AST-04).

    The client sends the whole catalog for the user's role; `mounted` forms are
    on the current page and carry their current values.
    """

    id: str = Field(pattern=FORM_ID_PATTERN)
    title: str = Field(max_length=MAX_DESCRIPTION_LENGTH)
    route: str = Field(max_length=MAX_PAGE_PATH_LENGTH)
    mounted: bool = False
    submittable: bool = False
    """The assistant may submit it when the user asks (D-64); otherwise the user submits."""
    fields: list[FormFieldSpec] = Field(max_length=MAX_FORM_FIELDS)


class PageIn(BaseModel):
    """The page the user is on when writing."""

    path: str = Field(min_length=1, max_length=MAX_PAGE_PATH_LENGTH, pattern=r"^/")
    attempt_id: int | None = None
    """Exercise shown by the player, if any: the tutor rules then apply."""


class AssistantRequest(BaseModel):
    """A message to the assistant, with the page and the shared forms."""

    message: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)
    page: PageIn
    forms: list[SharedFormSpec] = Field(default_factory=list, max_length=MAX_FORMS)


class NavigateAction(BaseModel):
    """Open a page of the application."""

    type: Literal["navigate"] = "navigate"
    path: str = Field(max_length=MAX_PAGE_PATH_LENGTH)


class FillFormAction(BaseModel):
    """Put values in a shared form; the user reviews and submits it, unless `submit`."""

    type: Literal["fill_form"] = "fill_form"
    form: str = Field(max_length=MAX_DESCRIPTION_LENGTH)
    values: dict[str, JsonValue]
    submit: bool = False
    """Submit the form right away; kept only for submittable forms (D-64)."""


AssistantAction = Annotated[NavigateAction | FillFormAction, Field(discriminator="type")]


class ToolName(StrEnum):
    """Read-only tools the planner may call (AST-03)."""

    READ_PAGE = "read_page"
    SEARCH_COURSE = "search_course"


class ToolCall(BaseModel):
    """A tool call chosen by the planner."""

    name: ToolName
    path: str | None = Field(default=None, max_length=MAX_PAGE_PATH_LENGTH)
    session_id: int | None = None
    query: str | None = Field(default=None, max_length=MAX_QUERY_LENGTH)


class AgentStep(BaseModel):
    """One planner decision: call a tool, or finish with actions (possibly none)."""

    tool: ToolCall | None = None
    actions: list[AssistantAction] = Field(default_factory=list, max_length=MAX_ACTIONS)


class AssistantMessageOut(BaseModel):
    """One message of the conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    page_path: str
    citations: list[str]
    actions: list[AssistantAction]
    model: str | None
    created_at: datetime


class AssistantStatus(BaseModel):
    """The planner is using a tool; shown to the user while it works."""

    tool: ToolName
    target: str


class AssistantActions(BaseModel):
    """Checked actions, sent before the reply so the page changes while it is written."""

    actions: list[AssistantAction]


class AssistantDelta(BaseModel):
    """A piece of the reply, ready to display."""

    text: str


class AssistantReply(BaseModel):
    """The stored reply, its sources and what was sent to the model (PRIV-03)."""

    message: AssistantMessageOut
    sources: list[CitationOut]
    sent_to_model: list[ChatMessage]
