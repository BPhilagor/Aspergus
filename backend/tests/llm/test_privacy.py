from app.llm.privacy import Pseudonymizer, pseudonym_for


def test_names_are_replaced_case_insensitively_including_first_names() -> None:
    privacy = Pseudonymizer({"Léa Müller": pseudonym_for(3)})
    text = "Léa Müller asked a question. LÉA thinks müller is wrong."
    sanitized = privacy.sanitize(text)
    assert "Léa" not in sanitized and "Müller" not in sanitized and "LÉA" not in sanitized
    assert sanitized.count("Student_3") == 3


def test_names_are_matched_on_word_boundaries_only() -> None:
    privacy = Pseudonymizer({"Al": "Student_1"})
    assert privacy.sanitize("Algebra with Al") == "Algebra with Student_1"


def test_emails_and_phone_numbers_are_removed() -> None:
    privacy = Pseudonymizer({})
    text = "Write to lea.m+test@ecole.ch or call +41 79 123 45 67 / 079 123 45 67."
    sanitized = privacy.sanitize(text)
    assert "ecole.ch" not in sanitized
    assert "123" not in sanitized
    assert sanitized.count("[phone]") == 2
    assert "[email]" in sanitized


def test_numbers_in_math_are_kept() -> None:
    privacy = Pseudonymizer({})
    text = "Compute 3/4 + 1/8 = 0.875 and 1250 - 75"
    assert privacy.sanitize(text) == text


def test_reidentify_restores_names_for_the_ui() -> None:
    privacy = Pseudonymizer({"Léa Müller": "Student_3"})
    assert privacy.reidentify("Well done Student_3!") == "Well done Léa Müller!"
