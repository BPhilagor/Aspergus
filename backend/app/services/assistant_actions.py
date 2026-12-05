"""Checks the actions the planner proposes before the client runs them (AST-04).

The model may only open known pages and put well-typed values in the fields of
the shared forms it was shown. Anything else is dropped, never guessed.
"""

import logging
from collections.abc import Callable
from typing import Final

from pydantic import JsonValue

from app.schemas.assistant import (
    AssistantAction,
    FieldKind,
    FillFormAction,
    FormFieldSpec,
    NavigateAction,
    SharedFormSpec,
)
from app.services.site_map import (
    PAGE_DESCRIPTIONS,
    ROUTE_TEMPLATES,
    RouteName,
    match_route,
    page_path,
)

logger = logging.getLogger(__name__)

MAX_TEXT_VALUE_LENGTH: Final[int] = 2000
TRUE_WORDS: Final[frozenset[str]] = frozenset({"true", "yes", "1"})
FALSE_WORDS: Final[frozenset[str]] = frozenset({"false", "no", "0"})


def _number(value: JsonValue, field: FormFieldSpec) -> int | float | None:
    """Read a number, clamped to the field bounds; integral values become ints."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    try:
        number = float(str(value).replace(",", "."))
    except ValueError:
        return None
    if field.minimum is not None:
        number = max(field.minimum, number)
    if field.maximum is not None:
        number = min(field.maximum, number)
    return int(number) if number.is_integer() else number


def _option(value: JsonValue, field: FormFieldSpec) -> str | None:
    """Match a value with one of the options, ignoring case; any text if there are none."""
    if not isinstance(value, str | int | float) or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not field.options:
        return text or None
    return next((o for o in field.options if o.casefold() == text.casefold()), None)


def _boolean(value: JsonValue) -> bool | None:
    """Read a boolean, also from words such as ``"yes"``."""
    if isinstance(value, bool):
        return value
    word = str(value).strip().casefold()
    return True if word in TRUE_WORDS else False if word in FALSE_WORDS else None


def _matching_options(value: JsonValue, field: FormFieldSpec) -> list[str]:
    """Options named by a value: the exact option, else every option containing it."""
    exact = _option(value, field)
    if exact is not None or not field.options or not isinstance(value, str):
        return [exact] if exact is not None else []
    term = value.strip().casefold()
    return [o for o in field.options if term and term in o.casefold()]


def _options(value: JsonValue, field: FormFieldSpec) -> list[JsonValue]:
    """Keep the options named by a list, in order and without duplicates.

    A word such as ``"fraction"`` selects every option containing it.
    """
    items = value if isinstance(value, list) else [value]
    chosen = [o for item in items for o in _matching_options(item, field)]
    return list(dict.fromkeys(chosen))


def _number_map(value: JsonValue, field: FormFieldSpec) -> dict[str, JsonValue] | None:
    """Keep the entries of a mapping whose key is an option and whose value is a number."""
    if not isinstance(value, dict):
        return None
    result: dict[str, JsonValue] = {}
    for key, item in value.items():
        name, number = _option(key, field), _number(item, field)
        if name is not None and number is not None:
            result[name] = number
    return result or None


def _text(value: JsonValue, _: FormFieldSpec) -> JsonValue:
    """Read a text value, truncated; structured values are refused."""
    if isinstance(value, dict | list) or value is None:
        return None
    return str(value)[:MAX_TEXT_VALUE_LENGTH]


COERCERS: Final[dict[FieldKind, Callable[[JsonValue, FormFieldSpec], JsonValue]]] = {
    FieldKind.TEXT: _text,
    FieldKind.TEXTAREA: _text,
    FieldKind.NUMBER: _number,
    FieldKind.SELECT: _option,
    FieldKind.MULTISELECT: _options,
    FieldKind.BOOLEAN: lambda value, _: _boolean(value),
    FieldKind.NUMBER_MAP: _number_map,
}


def coerce_value(field: FormFieldSpec, value: JsonValue) -> JsonValue:
    """Turn a value proposed by the model into a valid value of a field.

    Args:
        field: Field description.
        value: Proposed value.

    Returns:
        The checked value, or `None` (or an empty list) when it cannot fit the field.
    """
    return COERCERS[field.kind](value, field)


def _check_fill(action: FillFormAction, forms: dict[str, SharedFormSpec]) -> FillFormAction | None:
    """Keep the fields of a fill action that exist and get a valid value."""
    form = forms.get(action.form)
    if form is None:
        logger.info("Assistant action dropped: unknown form %s", action.form)
        return None
    values: dict[str, JsonValue] = {}
    for field in form.fields:
        if field.name in action.values:
            checked = coerce_value(field, action.values[field.name])
            if checked is not None and checked != []:
                values[field.name] = checked
    if not values:
        return None
    return FillFormAction(form=form.id, values=values, submit=action.submit and form.submittable)


def check_actions(
    actions: list[AssistantAction], forms: list[SharedFormSpec]
) -> list[AssistantAction]:
    """Keep the valid actions: known pages (one navigation at most) and checked form values.

    Args:
        actions: Actions proposed by the planner.
        forms: Shared forms sent by the client.

    Returns:
        The actions the client may run, in order.
    """
    by_id = {form.id: form for form in forms}
    checked: list[AssistantAction] = []
    navigated = False
    for action in actions:
        if isinstance(action, NavigateAction):
            if navigated or match_route(action.path) is None:
                logger.info("Assistant action dropped: navigation to %s", action.path)
                continue
            navigated = True
            checked.append(action)
        elif (fill := _check_fill(action, by_id)) is not None:
            checked.append(fill)
    return _align_navigation(checked, by_id)


def _align_navigation(
    actions: list[AssistantAction], forms: dict[str, SharedFormSpec]
) -> list[AssistantAction]:
    """Send the navigation to the page of a form filled after it.

    A form not on the current page is filled once its page opens. When the
    planner opens another page of the same resource (the player instead of the
    session page), the navigation is moved to the form's page, so the fill does
    not wait forever.

    Args:
        actions: Checked actions.
        forms: Shared forms by identifier.

    Returns:
        The actions, with the navigation retargeted if needed.
    """
    target = next((a for a in actions if isinstance(a, NavigateAction)), None)
    match = match_route(target.path) if target else None
    if target is None or match is None:
        return actions
    for action in actions:
        form = forms.get(action.form) if isinstance(action, FillFormAction) else None
        if form is None or form.mounted:
            continue
        name = _route_name(form.route)
        if name is not None and name != match.name:
            moved = NavigateAction(path=page_path(name, match.resource_id))
            logger.info("Assistant navigation moved to %s for form %s", moved.path, form.id)
            return [moved if a is target else a for a in actions]
    return actions


def _route_name(template: str) -> RouteName | None:
    """The page whose path template is `template`, if any."""
    return next((name for name, t in ROUTE_TEMPLATES.items() if t == template), None)


def describe_action(action: AssistantAction, forms: list[SharedFormSpec]) -> str:
    """Describe a checked action in words, for the reply model.

    Args:
        action: Checked action, already run in the browser.
        forms: Shared forms sent by the client, for their titles.

    Returns:
        One sentence saying what was done.
    """
    if isinstance(action, NavigateAction):
        match = match_route(action.path)
        page = PAGE_DESCRIPTIONS[match.name] if match else action.path
        return f"Opened this page for the user, who now sees it: {page}."
    titles = {form.id: form.title for form in forms}
    values = "; ".join(f"{name} = {value}" for name, value in action.values.items())
    title = titles.get(action.form, action.form)
    if action.submit:
        return (
            f"Filled and submitted the form '{title}' for the user: {values}. It is done: "
            "the platform runs it and takes the user to the result."
        )
    return f"Prefilled the form '{title}' (not submitted, the user checks it): {values}."
