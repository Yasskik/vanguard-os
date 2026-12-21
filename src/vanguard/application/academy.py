"""Contextual Academy MVP application service (strictly isolated from company facts)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from vanguard.domain.academy import ExerciseCheck, check_exercise_answer, get_lesson
from vanguard.domain.engine.registry import FormulaEntry
from vanguard.infrastructure.repositories.analysis_repo import (
    AcademyProgress,
    get_academy_progress,
    record_academy_attempt,
    toggle_academy_bookmark,
)


@dataclass(frozen=True)
class LessonState:
    entry: FormulaEntry
    progress: AcademyProgress


def open_lesson(conn: sqlite3.Connection, metric_id: str) -> LessonState:
    entry = get_lesson(metric_id)
    progress = get_academy_progress(conn, metric_id)
    return LessonState(entry=entry, progress=progress)


def submit_exercise(
    conn: sqlite3.Connection, metric_id: str, raw_answer: str
) -> tuple[ExerciseCheck, AcademyProgress]:
    chk = check_exercise_answer(metric_id, raw_answer)
    progress = record_academy_attempt(conn, metric_id, is_correct=chk.correct, answer=raw_answer)
    return chk, progress


def toggle_bookmark(conn: sqlite3.Connection, metric_id: str) -> AcademyProgress:
    return toggle_academy_bookmark(conn, metric_id)
