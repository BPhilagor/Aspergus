"""Content of the demo class: a fractions sequence for ~11-year-olds (Q-03 proposal).

Texts are in French on purpose: they are localized demo content (rules, section 1).
Each exercise comes with the student's typical wrong answer, so the seeded
attempts show realistic gaps and misconceptions.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from app.models.user import Language

Values = Mapping[str, int | float]


@dataclass(frozen=True)
class DemoExercise:
    """A template, how much easier or harder it is than average, and a typical mistake.

    Attributes:
        template: Raw exercise template (format v1).
        ability_shift: Added to a student's base success probability.
        wrong_answer: Typical wrong answer for drawn values; None for MCQs
            (a wrong option carrying a misconception is chosen instead).
    """

    template: dict[str, object]
    ability_shift: float
    wrong_answer: Callable[[Values], str] | None = None


CLASS_NAME: Final[str] = "6P Les Écureuils"
SESSION_TITLE: Final[str] = "Fractions : comparer et additionner"
SESSION_DESCRIPTION: Final[str] = "Séquence de la semaine : comparer, simplifier, additionner."
SESSION_LANGUAGE: Final[Language] = Language.FR
COURSE_TITLE: Final[str] = "Cours : les fractions"
COURSE_FILE: Final[Path] = Path(__file__).parent / "fractions_course.md"
TEACHER_NAME: Final[str] = "Mme Rochat"
EMAIL_DOMAIN: Final[str] = "demo.example.org"

STUDENTS: Final[tuple[tuple[str, Language], ...]] = (
    ("Léa", Language.FR),
    ("Noah", Language.FR),
    ("Chloé", Language.FR),
    ("Liam", Language.FR),
    ("Emma", Language.FR),
    ("Gabriel", Language.FR),
    ("Zoé", Language.FR),
    ("Nathan", Language.FR),
    ("Inès", Language.FR),
    ("Samuel", Language.FR),
    ("Mila", Language.FR),
    ("Adrien", Language.FR),
    ("Lina", Language.FR),
    ("Luca", Language.IT),
    ("Giulia", Language.IT),
    ("Jonas", Language.DE),
    ("Lena", Language.DE),
    ("Elias", Language.DE),
    ("Mia", Language.DE),
    ("Amir", Language.EN),
)

EXERCISES: Final[tuple[DemoExercise, ...]] = (
    DemoExercise(
        template={
            "type": "mcq",
            "skill": "fractions.comparison",
            "difficulty": 1,
            "language": "fr",
            "prompt": "Quelle fraction est la plus grande ?",
            "options": [
                {"id": "a", "text": "1/3", "correct": True},
                {
                    "id": "b",
                    "text": "1/4",
                    "misconception": "fractions.bigger_denominator_is_bigger",
                },
                {
                    "id": "c",
                    "text": "Elles sont égales",
                    "misconception": "fractions.ignores_parts",
                },
            ],
            "hints": ["Imagine un gâteau coupé en 3 parts et un autre coupé en 4 parts."],
            "explanation": "Plus on coupe en parts nombreuses, plus chaque part est petite.",
        },
        ability_shift=0.15,
    ),
    DemoExercise(
        template={
            "type": "mcq",
            "skill": "fractions.equivalence",
            "difficulty": 1,
            "language": "fr",
            "prompt": "Quelle fraction est égale à 2/4 ?",
            "options": [
                {"id": "a", "text": "1/2", "correct": True},
                {
                    "id": "b",
                    "text": "2/8",
                    "misconception": "fractions.scales_denominator_only",
                },
                {"id": "c", "text": "4/6", "misconception": "fractions.adds_same_number"},
            ],
            "hints": ["Divise le numérateur et le dénominateur par le même nombre."],
            "explanation": "2/4 = (2 : 2)/(4 : 2) = 1/2.",
        },
        ability_shift=0.05,
    ),
    DemoExercise(
        template={
            "type": "numeric",
            "skill": "fractions.addition_same_denominator",
            "difficulty": 1,
            "language": "fr",
            "prompt": "Calcule {a}/{b} + {c}/{b}. Tu peux répondre par une fraction.",
            "params": {
                "a": {"kind": "int", "min": 1, "max": 4},
                "b": {"kind": "choice", "values": [5, 7, 8, 9]},
                "c": {"kind": "int", "min": 1, "max": 4},
            },
            "solution": {"expr": "(a + c) / b", "tolerance": 0.01},
            "hints": [
                "Les deux fractions ont le même dénominateur.",
                "On additionne les numérateurs et on garde le dénominateur {b}.",
            ],
            "explanation": "{a}/{b} + {c}/{b} = ({a} + {c})/{b}.",
            "widget": {"kind": "fraction_bars", "bind": ["a", "b", "c", "b"]},
        },
        ability_shift=0.1,
        wrong_answer=lambda v: f"{int(v['a'] + v['c'])}/{int(2 * v['b'])}",
    ),
    DemoExercise(
        template={
            "type": "mcq",
            "skill": "fractions.addition_different_denominators",
            "difficulty": 2,
            "language": "fr",
            "prompt": "Combien font 1/2 + 1/3 ?",
            "options": [
                {"id": "a", "text": "5/6", "correct": True},
                {"id": "b", "text": "2/5", "misconception": "fractions.adds_denominators"},
                {"id": "c", "text": "2/6", "misconception": "fractions.adds_numerators_only"},
            ],
            "hints": [
                "Cherche un dénominateur commun à 2 et 3.",
                "1/2 = 3/6 et 1/3 = 2/6.",
            ],
            "explanation": "1/2 + 1/3 = 3/6 + 2/6 = 5/6.",
        },
        ability_shift=-0.35,
    ),
    DemoExercise(
        template={
            "type": "numeric",
            "skill": "fractions.addition_different_denominators",
            "difficulty": 3,
            "language": "fr",
            "prompt": "Calcule {a}/{b} + {c}/{d}. Tu peux répondre par une fraction.",
            "params": {
                "a": {"kind": "int", "min": 1, "max": 3},
                "b": {"kind": "choice", "values": [2, 3, 4, 5]},
                "c": {"kind": "int", "min": 1, "max": 3},
                "d": {"kind": "choice", "values": [3, 4, 6, 8, 10]},
            },
            "derived": {"common": "lcm(b, d)"},
            "constraints": ["b != d", "a < b", "c < d"],
            "solution": {"expr": "a / b + c / d", "tolerance": 0.01},
            "hints": [
                "Il faut d\u2019abord un dénominateur commun.",
                "Le plus petit dénominateur commun est {common}.",
            ],
            "explanation": "On écrit les deux fractions sur {common}, puis on additionne.",
            "widget": {"kind": "fraction_bars", "bind": ["a", "b", "c", "d"]},
        },
        ability_shift=-0.4,
        wrong_answer=lambda v: f"{int(v['a'] + v['c'])}/{int(v['b'] + v['d'])}",
    ),
    DemoExercise(
        template={
            "type": "numeric",
            "skill": "fractions.of_quantity",
            "difficulty": 2,
            "language": "fr",
            "prompt": (
                "Léo a {n} billes. Il en donne les {a}/{b} à sa sœur. Combien en donne-t-il ?"
            ),
            "params": {
                "a": {"kind": "int", "min": 2, "max": 5},
                "b": {"kind": "choice", "values": [3, 4, 5, 6]},
                "k": {"kind": "int", "min": 2, "max": 6},
            },
            "derived": {"n": "b * k"},
            "constraints": ["a < b"],
            "solution": {"expr": "a * k", "tolerance": 0},
            "hints": [
                "Commence par trouver 1/{b} de {n}.",
                "1/{b} de {n} = {k}. Combien font {a} fois cette part ?",
            ],
            "explanation": "{n} : {b} = {k}, puis {k} \u00d7 {a} = la réponse.",
            "unit": "billes",
        },
        ability_shift=-0.05,
        wrong_answer=lambda v: str(int(v["k"])),
    ),
)
