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
from app.services.site_map import match_route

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


def _options(value: JsonValue, field: FormFieldSpec) -> list[JsonValue]:
    """Keep the known options of a list, in order and without duplicates."""
    items = value if isinstance(value, list) else [value]
    chosen = [o for o in (_option(item, field) for item in items) if o is not None]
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
    return FillFormAction(form=form.id, values=values) if values else None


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
    return checked
