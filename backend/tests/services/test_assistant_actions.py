from app.schemas.assistant import (
    FieldKind,
    FillFormAction,
    FormFieldSpec,
    NavigateAction,
    SharedFormSpec,
)
from app.services.assistant_actions import MAX_TEXT_VALUE_LENGTH, check_actions, coerce_value


def field(kind: FieldKind, **extra: object) -> FormFieldSpec:
    return FormFieldSpec.model_validate({"name": "f", "kind": kind, **extra})


def test_numbers_are_parsed_and_clamped() -> None:
    bounded = field(FieldKind.NUMBER, minimum=1, maximum=10)
    assert coerce_value(bounded, "3,5") == 3.5
    assert coerce_value(bounded, 99) == 10
    assert coerce_value(bounded, "4") == 4
    assert coerce_value(bounded, True) is None
    assert coerce_value(bounded, "many") is None


def test_options_must_be_known_and_keep_their_spelling() -> None:
    select = field(FieldKind.SELECT, options=["fr", "de"])
    assert coerce_value(select, "DE") == "de"
    assert coerce_value(select, "it") is None
    assert coerce_value(field(FieldKind.SELECT), "free text") == "free text"
    multi = field(FieldKind.MULTISELECT, options=["numeric", "mcq"])
    assert coerce_value(multi, ["MCQ", "essay", "mcq"]) == ["mcq"]
    assert coerce_value(multi, "numeric") == ["numeric"]


def test_texts_booleans_and_maps() -> None:
    assert coerce_value(field(FieldKind.TEXT), 12) == "12"
    assert coerce_value(field(FieldKind.TEXTAREA), "x" * (MAX_TEXT_VALUE_LENGTH + 5)) == (
        "x" * MAX_TEXT_VALUE_LENGTH
    )
    assert coerce_value(field(FieldKind.TEXT), {"a": 1}) is None
    assert coerce_value(field(FieldKind.BOOLEAN), "yes") is True
    assert coerce_value(field(FieldKind.BOOLEAN), "maybe") is None
    counts = field(FieldKind.NUMBER_MAP, options=["a.b", "c.d"], minimum=1, maximum=30)
    assert coerce_value(counts, {"a.b": 40, "x.y": 2, "c.d": "n"}) == {"a.b": 30}
    assert coerce_value(counts, [1]) is None


def test_check_actions_keeps_known_pages_and_fields_only() -> None:
    form = SharedFormSpec(
        id="join_class",
        title="Join",
        route="/classes",
        fields=[FormFieldSpec(name="join_code", kind=FieldKind.TEXT)],
    )
    actions = [
        NavigateAction(path="/admin"),
        NavigateAction(path="/classes/2"),
        NavigateAction(path="/classes/3"),
        FillFormAction(form="unknown", values={"join_code": "A"}),
        FillFormAction(form="join_class", values={"other": "x"}),
        FillFormAction(form="join_class", values={"join_code": "ABC123", "other": "x"}),
    ]
    assert check_actions(actions, [form]) == [
        NavigateAction(path="/classes/2"),
        FillFormAction(form="join_class", values={"join_code": "ABC123"}),
    ]
