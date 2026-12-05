from app.schemas.assistant import (
    FieldKind,
    FillFormAction,
    FormFieldSpec,
    NavigateAction,
    SharedFormSpec,
)
from app.services.assistant_actions import (
    MAX_TEXT_VALUE_LENGTH,
    check_actions,
    coerce_value,
    describe_action,
)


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
    skills = field(
        FieldKind.MULTISELECT, options=["fractions.addition", "fractions.simplify", "geo"]
    )
    assert coerce_value(skills, ["Fraction"]) == ["fractions.addition", "fractions.simplify"]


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
        mounted=True,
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


def test_only_submittable_forms_can_be_submitted() -> None:
    fields = [FormFieldSpec(name="skills", kind=FieldKind.MULTISELECT, options=["a.b"])]
    review = SharedFormSpec(id="review_gaps", title="R", route="/", submittable=True, fields=fields)
    other = SharedFormSpec(id="create_class", title="C", route="/", fields=fields)
    actions = [
        FillFormAction(form="review_gaps", values={"skills": ["a.b"]}, submit=True),
        FillFormAction(form="create_class", values={"skills": ["a.b"]}, submit=True),
    ]
    checked = check_actions(actions, [review, other])
    assert [a.submit for a in checked if isinstance(a, FillFormAction)] == [True, False]
    assert "submitted" in describe_action(checked[0], [review, other])
    assert "not submitted" in describe_action(checked[1], [review, other])


def test_the_navigation_goes_to_the_page_of_a_form_filled_after_it() -> None:
    fields = [FormFieldSpec(name="skills", kind=FieldKind.MULTISELECT)]
    review = SharedFormSpec(id="review_gaps", title="R", route="/sessions/{id}", fields=fields)
    fill = FillFormAction(form="review_gaps", values={"skills": ["a.b"]}, submit=True)
    to_player = [NavigateAction(path="/sessions/4/play"), fill]
    assert check_actions(to_player, [review])[0] == NavigateAction(path="/sessions/4")
    to_form = [NavigateAction(path="/sessions/4"), fill]
    assert check_actions(to_form, [review])[0] == NavigateAction(path="/sessions/4")
    mounted = review.model_copy(update={"mounted": True})
    assert check_actions(to_player, [mounted])[0] == NavigateAction(path="/sessions/4/play")
