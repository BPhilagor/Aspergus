# Exercise Template Format (version 1)

> Requirements: FMT-01..07. Implementation: `backend/app/schemas/exercise.py`
> (schema) and `backend/app/services/exercise_engine.py` (validation,
> instantiation, answer checking). **Keep this file and the schema in sync.**

An exercise is a JSON **template**. A template can be **parametric**: values are
drawn at random for each attempt, and the solution is **computed by code** from
an expression, never by the LLM (NFR-04, D-10).

Teachers can also fill in a **form** in the session editor (SES-02). It builds a fixed
template (no `params`): the typed answer becomes the solution expression (`3/4` → `"0.75"`),
choices get ids `a`, `b`, … and the misconception tag only on wrong choices.

## Example: numeric

```json
{
  "format_version": 1,
  "type": "numeric",
  "id": "frac-add-01",
  "skill": "fractions.addition",
  "difficulty": 2,
  "language": "fr",
  "prompt": "Calcule {a}/{b} + {c}/{d}. Donne le résultat en décimal.",
  "params": {
    "a": { "kind": "int", "min": 1, "max": 9 },
    "b": { "kind": "int", "min": 2, "max": 9 },
    "c": { "kind": "int", "min": 1, "max": 9 },
    "d": { "kind": "choice", "values": [2, 4, 5, 10] }
  },
  "derived": { "common": "lcm(b, d)" },
  "constraints": ["b != d"],
  "solution": { "expr": "a/b + c/d", "tolerance": 0.01 },
  "hints": [
    "Pour additionner deux fractions, il faut un dénominateur commun.",
    "Le plus petit dénominateur commun est {common}."
  ],
  "explanation": "On met les fractions au dénominateur {common}, puis on additionne les numérateurs.",
  "widget": { "kind": "fraction_bars", "bind": ["a", "b", "c", "d"] },
  "source_refs": ["doc:3"]
}
```

## Example: multiple choice

```json
{
  "type": "mcq",
  "skill": "fractions.comparison",
  "difficulty": 1,
  "language": "de",
  "prompt": "Welche Zahl ist grösser?",
  "options": [
    { "id": "a", "text": "1/2", "correct": true },
    { "id": "b", "text": "1/3", "misconception": "fractions.bigger_denominator_is_bigger" }
  ],
  "shuffle": true,
  "explanation": "Ein grösserer Nenner bedeutet kleinere Teile."
}
```

## Fields

Unknown fields are **rejected**, so typos are caught.

| Field | Type | Required | Notes |
|---|---|---|---|
| `format_version` | `1` | no (default `1`) | Bumped on breaking changes |
| `type` | `"numeric"` \| `"mcq"` \| `"short_text"` | yes | Discriminator |
| `id` | string ≤ 80 | no | Author's own reference |
| `skill` | string | yes | Dotted lowercase tag: `^[a-z0-9_]+(\.[a-z0-9_]+)*$`, e.g. `fractions.addition` (FMT-03) |
| `difficulty` | int 1–5 | yes | |
| `language` | `fr` \| `de` \| `it` \| `en` | yes | Language of the texts; also sets the decimal separator for display |
| `prompt` | text ≤ 2000 | yes | May contain `{name}` placeholders |
| `params` | map name → param | no | ≤ 10. See *Parameters* |
| `derived` | map name → expression | no | Computed in declaration order; may use params and earlier derived values |
| `constraints` | list of expressions | no | All must be true; otherwise values are redrawn (max 200 tries) |
| `hints` | list of text | no | ≤ 5, progressive, may contain placeholders |
| `explanation` | text | yes | Shown after answering; may contain placeholders |
| `widget` | `{kind, bind}` | no | Interactive drawing, see *Widgets* (FMT-06) |
| `source_refs` | list of strings | no | Teacher document references, e.g. `doc:3` |

**Numeric only:** `solution: {expr, tolerance ≥ 0}` (tolerance is absolute,
default `0`), optional `unit` (≤ 20 chars).

**MCQ only:** `options` (2–6), each `{id, text, correct, misconception?}`.
`id` matches `^[a-z0-9_]+$` and is unique. **Exactly one** option is correct,
and the correct option cannot carry a `misconception`. Option texts may contain
placeholders. `shuffle` (default `true`) shuffles options per instance.
`misconception` uses the same dotted tag syntax as `skill` (FMT-05).

**Short text only (FMT-02):** `accepted` (1–10 answers, each ≤ 100 chars, may contain
placeholders) and `case_sensitive` (default `false`). The accepted list is the teacher's
rubric; the check is done by code, never by a model (D-50). The generator does not produce
this type.

```json
{
  "type": "short_text",
  "skill": "geography.capitals",
  "difficulty": 1,
  "language": "fr",
  "prompt": "Quelle est la ville fédérale de la Suisse ?",
  "accepted": ["Berne", "Bern"],
  "explanation": "Le Parlement et le gouvernement siègent à Berne."
}
```

### Parameters

| Kind | Shape | Draw |
|---|---|---|
| `int` | `{"kind": "int", "min": 1, "max": 9}` | Uniform integer in `[min, max]` (`min ≤ max`) |
| `choice` | `{"kind": "choice", "values": [2, 4, 0.5]}` | Uniform pick among 1–50 numbers |

Variable names (params and derived) match `^[a-z_][a-z0-9_]*$` and cannot
reuse a reserved name (functions and constants below).

### Widgets

A closed catalog (D-13). `bind` lists param or derived names, in the order below. Only bound
values are sent to the student (`PublicExercise.values`), never the other variables.

| Kind | `bind` | Drawing | Reaction to the student |
|---|---|---|---|
| `fraction_bars` | 2, 4 or 6 names: numerator/denominator pairs | One bar per fraction, split into equal parts | A "your answer" bar follows the typed number (0 to 3) |
| `number_line` | `[min, max]` or `[min, max, step]` (default step: a tenth of the range) | Graduated line | Clicking or arrow keys pick the snapped value and fill the answer field |
| `function_graph` | 1 to 4 polynomial coefficients, highest degree first | Curve on x ∈ [−10, 10] | The point (answer, f(answer)) is marked, for example to check a root |

Teachers configure a widget in the template (JSON editor) and check it in the preview, where it
is drawn with the expected answer (SES-06). Widgets with missing values are not drawn.

### Expressions

Used by `derived`, `constraints` and `solution.expr`. They are parsed with
Python's `ast` module (parsing does not run code) and evaluated with
`simpleeval`. **`eval` and `exec` are never used.**

- Operators: `+ - * / // % **`, comparisons, `and`, `or`, `not`.
- Functions: `abs`, `min`, `max`, `round`, `sqrt`, `floor`, `ceil`, `gcd`, `lcm`.
- Constants: `pi`, `e`.
- A value expression must produce a finite number.

### Placeholders

`{name}` in any text is replaced by the formatted value of a param or derived
variable. Braces holding an expression over variables (`{a + c}`) are rejected: compute it in
`derived`. Braces without variables (`{1, 2, 3}`) are plain text. Integral values are shown without decimals. Other values are rounded
to 4 decimals and use a comma for `fr`, `de` and `it` (`0,75`).

## Validation (FMT-07)

`parse_template` validates in two steps:

1. **Schema:** types, ranges, unknown fields, unknown names in placeholders,
   expressions and widget bindings, MCQ rules. Errors are returned field by field:

   ```json
   {
     "code": "invalid_template",
     "message": "Invalid exercise template",
     "details": [{ "loc": ["numeric", "difficulty"], "message": "Input should be less than or equal to 5" }]
   }
   ```

2. **Dry run:** the template is instantiated 20 times with a fixed seed (once if
   it has no params). Errors such as division by zero or impossible constraints
   reject the template. This is also the first step of the verifier (GEN-02).

## Instances and answers

- An **instance** holds the drawn values, the rendered texts and the computed
  solution. Students receive a **public view** without the solution, the
  correctness flags or the misconceptions (`to_public`).
- **Numeric answers** accept `0.75`, `0,75`, `3/4`, `-2` and Swiss thousands
  separators (`1'000`). Correct if `|answer − solution| ≤ tolerance`.
- **Short-text answers** are correct if they equal an accepted answer after normalization:
  Unicode NFC, surrounding spaces and final `.!?;:` removed, inner spaces collapsed, case
  ignored unless `case_sensitive`. Accents count (`ou` ≠ `où`), so list variants.
- **MCQ answers** are option ids. A wrong option returns its `misconception`,
  which feeds the diagnosis (STAT-02).
