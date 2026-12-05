from app.schemas.assistant import FillFormAction, NavigateAction
from app.services.assistant_review import REVIEW_REQUEST, targeted_session


def test_targeted_session_comes_from_the_navigation_or_the_review_form() -> None:
    fill = FillFormAction(form="review_gaps", values={"skills": ["a.b"]}, submit=True)
    assert targeted_session([NavigateAction(path="/sessions/3/play")], "/classes") == 3
    assert targeted_session([fill], "/sessions/5") == 5
    assert targeted_session([NavigateAction(path="/classes/1")], "/sessions/5") is None
    assert targeted_session([], "/sessions/5") is None


def test_review_requests_are_recognized_in_four_languages() -> None:
    for message in ["lance ma révision", "Ich will wiederholen", "ripassare", "Start my review"]:
        assert REVIEW_REQUEST.search(message)
    assert not REVIEW_REQUEST.search("lance la séance de fractions")
