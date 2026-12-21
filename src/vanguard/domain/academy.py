"""Academy MVP domain: contextual Learn cards and isolated exercises. Pure domain."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from vanguard.domain.engine.registry import FORMULA_REGISTRY, REGISTRY_VERSION, FormulaEntry

ACADEMY_CONTENT_VERSION = REGISTRY_VERSION


@dataclass(frozen=True)
class ExerciseCheck:
    lesson_id: str
    correct: bool
    user_value: str
    expected_value: str
    tolerance: str
    feedback: str


def list_lessons() -> list[FormulaEntry]:
    return list(FORMULA_REGISTRY.values())


def get_lesson(metric_id: str) -> FormulaEntry:
    if metric_id not in FORMULA_REGISTRY:
        raise KeyError(f"no lesson registered for metric: {metric_id}")
    return FORMULA_REGISTRY[metric_id]


def check_exercise_answer(metric_id: str, raw_answer: str) -> ExerciseCheck:
    entry = get_lesson(metric_id)
    cleaned = raw_answer.strip()
    is_percent = cleaned.endswith("%")
    if is_percent:
        cleaned = cleaned[:-1].strip()
    try:
        if len(cleaned) > 80:
            raise InvalidOperation
        user_dec = Decimal(cleaned)
        if not user_dec.is_finite() or abs(user_dec.adjusted()) > 100:
            raise InvalidOperation
        if is_percent:
            if entry.unit != "fraction":
                raise InvalidOperation
            user_dec /= Decimal(100)
    except InvalidOperation:
        return ExerciseCheck(
            lesson_id=metric_id,
            correct=False,
            user_value=raw_answer.strip(),
            expected_value=entry.exercise_expected,
            tolerance=entry.exercise_tolerance,
            feedback=(
                f"Could not parse {raw_answer!r} as a decimal number. "
                f"Hint: {entry.exercise_explanation}"
            ),
        )
    expected = Decimal(entry.exercise_expected)
    tol = Decimal(entry.exercise_tolerance)
    ok = abs(user_dec - expected) <= tol
    feedback = (
        f"Correct! {entry.exercise_explanation}"
        if ok
        else (
            f"Not quite (you entered {format(user_dec, 'f')}, expected {entry.exercise_expected} "
            f"± {entry.exercise_tolerance}). {entry.exercise_explanation}"
        )
    )
    return ExerciseCheck(
        lesson_id=metric_id,
        correct=ok,
        user_value=format(user_dec, "f"),
        expected_value=entry.exercise_expected,
        tolerance=entry.exercise_tolerance,
        feedback=feedback,
    )
