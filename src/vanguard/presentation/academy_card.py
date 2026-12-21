"""Contextual Academy Learn card & interactive exercise dialog."""

from __future__ import annotations

import sqlite3

from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from vanguard.application.academy import open_lesson, submit_exercise, toggle_bookmark
from vanguard.domain.engine.registry import REGISTRY_VERSION
from vanguard.domain.engine.results import MetricResult


class AcademyLessonDialog(QDialog):
    """Contextual Learn card opened from any metric; preserves analysis state."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        metric_id: str,
        live_result: MetricResult | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._conn = conn
        self._metric_id = metric_id
        self._state = open_lesson(conn, metric_id)
        entry = self._state.entry

        self.setWindowTitle(f"Academy · {entry.name_en}")
        self.resize(740, 660)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title_box = QVBoxLayout()
        t_lbl = QLabel(f"{entry.name_en}  ({entry.name_ar})")
        t_lbl.setObjectName("pageTitle")
        title_box.addWidget(t_lbl)
        sub = QLabel(
            f"Category: {entry.category} · Formula Registry v{REGISTRY_VERSION} · Isolated Academy Progress"
        )
        sub.setObjectName("kvKey")
        title_box.addWidget(sub)
        hdr.addLayout(title_box, 1)

        self.btn_bookmark = QPushButton(
            "Bookmarked" if self._state.progress.bookmarked else "Bookmark"
        )
        self.btn_bookmark.clicked.connect(self._on_bookmark)
        hdr.addWidget(self.btn_bookmark)
        root.addLayout(hdr)

        scroll = QScrollArea()
        from PySide6.QtCore import Qt

        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body_w = QWidget()
        body = QVBoxLayout(body_w)
        body.setContentsMargins(0, 0, 8, 0)
        body.setSpacing(10)

        def _card_box(heading: str, text: str, *, mono: bool = False) -> QFrame:
            f = QFrame()
            f.setObjectName("card")
            fl = QVBoxLayout(f)
            fl.setContentsMargins(14, 10, 14, 10)
            fl.setSpacing(4)
            h = QLabel(heading)
            h.setObjectName("panelTitle")
            fl.addWidget(h)
            c = QLabel(text)
            c.setWordWrap(True)
            if mono:
                c.setObjectName("kvMono")
            fl.addWidget(c)
            return f

        body.addWidget(_card_box("Formula", entry.expression, mono=True))
        body.addWidget(
            _card_box(
                "Definition & Intuition",
                f"{entry.definition}\n\nInterpretation: {entry.interpretation}",
            )
        )

        if live_result is not None:
            op_lines = [
                f"• {o.name}: {format(o.value, ',') if o.value is not None else o.value_state.value} ({o.period_end})"
                for o in live_result.operands
            ]
            live_txt = (
                f"Current Result ({live_result.period_end}): {live_result.format_display()}  [{live_result.status.value}]\n"
                + "\n".join(op_lines)
            )
            if live_result.warnings:
                live_txt += "\nWarnings: " + "; ".join(live_result.warnings)
            body.addWidget(_card_box("Live Company Operands (Read-Only)", live_txt, mono=True))

        body.addWidget(_card_box("Worked Synthetic Example", entry.worked_example))
        body.addWidget(
            _card_box(
                "Common Errors & Limitations",
                f"Common errors: {entry.common_errors}\n\nLimitations: {entry.limitations}",
            )
        )

        # Interactive Exercise
        ex_box = QFrame()
        ex_box.setObjectName("card")
        ex_l = QVBoxLayout(ex_box)
        ex_l.setContentsMargins(14, 12, 14, 12)
        ex_l.setSpacing(8)
        ex_h = QLabel("Quick Concept Check (Synthetic Practice — Never Modifies Company Facts)")
        ex_h.setObjectName("panelTitle")
        ex_l.addWidget(ex_h)

        q_lbl = QLabel(entry.exercise_question)
        q_lbl.setWordWrap(True)
        ex_l.addWidget(q_lbl)

        ans_row = QHBoxLayout()
        self.answer_edit = QLineEdit()
        self.answer_edit.setPlaceholderText("Enter numeric answer (e.g. 0.25 or 25.0)...")
        ans_row.addWidget(self.answer_edit, 1)

        self.btn_submit = QPushButton("Check Answer")
        self.btn_submit.setObjectName("primaryBtn")
        self.btn_submit.clicked.connect(self._on_submit)
        ans_row.addWidget(self.btn_submit)
        ex_l.addLayout(ans_row)

        self.progress_lbl = QLabel(self._progress_text())
        self.progress_lbl.setObjectName("kvKey")
        ex_l.addWidget(self.progress_lbl)

        self.feedback_lbl = QLabel("")
        self.feedback_lbl.setWordWrap(True)
        ex_l.addWidget(self.feedback_lbl)
        body.addWidget(ex_box)

        scroll.setWidget(body_w)
        root.addWidget(scroll, 1)

        close_row = QHBoxLayout()
        close_row.addStretch(1)
        btn_close = QPushButton("Return to Analysis")
        btn_close.clicked.connect(self.accept)
        close_row.addWidget(btn_close)
        root.addLayout(close_row)

    def _progress_text(self) -> str:
        p = self._state.progress
        return f"Attempts: {p.attempts} · Correct: {p.correct}"

    def _on_submit(self) -> None:
        raw = self.answer_edit.text().strip()
        if not raw:
            self.feedback_lbl.setText("Enter a numeric answer before checking.")
            return
        chk, prog = submit_exercise(self._conn, self._metric_id, raw)
        self._state = open_lesson(self._conn, self._metric_id)
        self.feedback_lbl.setText(chk.feedback)
        self.progress_lbl.setText(f"Attempts: {prog.attempts} · Correct: {prog.correct}")

    def _on_bookmark(self) -> None:
        prog = toggle_bookmark(self._conn, self._metric_id)
        self.btn_bookmark.setText("Bookmarked" if prog.bookmarked else "Bookmark")
