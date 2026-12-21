"""Searchable original Academy paths and review queue; no changes to financial facts."""

from __future__ import annotations

from contextlib import closing
from pathlib import Path

from PySide6 import QtWidgets as W

from vanguard.application.academy import open_lesson
from vanguard.application.academy_paths import (
    GUIDES,
    PATHS,
    Review,
    get_review,
    learning_summary,
    path_for,
    save_review,
)
from vanguard.domain.engine.registry import FORMULA_REGISTRY
from vanguard.infrastructure.db import connect
from vanguard.presentation.academy_card import AcademyLessonDialog
from vanguard.presentation.market import _button, _table


class AcademyPage(W.QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.db: Path | None = None
        self.ids: list[str] = []
        root = W.QVBoxLayout(self)
        title = W.QLabel("VANGUARD Academy")
        title.setObjectName("sectionTitle")
        root.addWidget(title)
        self.summary = W.QLabel("")
        self.summary.setWordWrap(True)
        root.addWidget(self.summary)
        filters = W.QHBoxLayout()
        self.path = W.QComboBox()
        self.path.addItem("All formula lessons")
        self.path.addItems(PATHS)
        self.search = W.QLineEdit()
        self.search.setPlaceholderText("Search formula or concept")
        filters.addWidget(self.path)
        filters.addWidget(self.search, 1)
        root.addLayout(filters)
        self.guide = W.QLabel("Choose a study path for a guided transfer exercise.")
        self.guide.setWordWrap(True)
        root.addWidget(self.guide)
        self.answer = W.QLabel("")
        self.answer.setWordWrap(True)
        root.addWidget(self.answer)
        self.show_answer = _button("Reveal guide answer", self.reveal)
        root.addWidget(self.show_answer)
        self.table = _table(["Lesson", "Study path", "Progress", "Review date"])
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        head = self.table.horizontalHeader()
        head.setSectionResizeMode(0, W.QHeaderView.ResizeMode.Stretch)
        head.setSectionResizeMode(1, W.QHeaderView.ResizeMode.ResizeToContents)
        head.setSectionResizeMode(2, W.QHeaderView.ResizeMode.ResizeToContents)
        head.setSectionResizeMode(3, W.QHeaderView.ResizeMode.ResizeToContents)
        self.table.setWordWrap(True)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_selected())
        root.addWidget(self.table, 1)
        row = W.QHBoxLayout()
        row.addWidget(_button("Open lesson", self.open_selected))
        row.addWidget(_button("Review notes", self.edit_review))
        root.addLayout(row)
        self.path.currentIndexChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)

    def set_workspace(self, db: Path) -> None:
        self.db = db
        self.refresh()

    def refresh(self, *_: object) -> None:
        if self.db is None:
            return
        path = self.path.currentText()
        guide = GUIDES.get(path)
        self.guide.setText(
            guide[0] + "\nChallenge: " + guide[1]
            if guide
            else "Choose a study path for a guided transfer exercise."
        )
        self.answer.clear()
        self.show_answer.setEnabled(guide is not None)
        q = self.search.text().strip().casefold()
        self.ids = [
            k
            for k, e in FORMULA_REGISTRY.items()
            if (self.path.currentIndex() == 0 or path_for(k) == path)
            and (not q or q in (e.name_en + " " + k + " " + e.category).casefold())
        ]
        with closing(connect(self.db, create=False)) as conn:
            done, total, due = learning_summary(conn)
            self.summary.setText(
                f"{done}/{total} formula lessons practiced correctly · {due} review(s) due · local learning only"
            )
            self.table.setRowCount(len(self.ids))
            for i, k in enumerate(self.ids):
                state = open_lesson(conn, k)
                review = get_review(conn, k)
                for j, v in enumerate(
                    (
                        state.entry.name_en,
                        path_for(k),
                        f"{state.progress.correct}/{state.progress.attempts} correct"
                        + (" · Bookmark" if state.progress.bookmarked else ""),
                        review.review_date or "—",
                    )
                ):
                    item = W.QTableWidgetItem(v)
                    item.setToolTip(v)
                    self.table.setItem(i, j, item)

    def reveal(self) -> None:
        guide = GUIDES.get(self.path.currentText())
        if guide:
            self.answer.setText(guide[2])

    def open_selected(self) -> None:
        if self.db is None:
            return
        ix = self.table.currentRow()
        if not 0 <= ix < len(self.ids):
            return
        with closing(connect(self.db, create=False)) as conn:
            AcademyLessonDialog(conn, self.ids[ix], parent=self).exec()
        self.refresh()

    def edit_review(self) -> None:
        if self.db is None:
            return
        ix = self.table.currentRow()
        if not 0 <= ix < len(self.ids):
            return
        lesson_id = self.ids[ix]
        with closing(connect(self.db, create=False)) as conn:
            old = get_review(conn, lesson_id)
            dlg = W.QDialog(self)
            dlg.setWindowTitle("Personal lesson review")
            form = W.QFormLayout(dlg)
            confidence = W.QSpinBox()
            confidence.setRange(0, 5)
            confidence.setValue(old.confidence)
            notes = W.QPlainTextEdit(old.notes)
            review = W.QLineEdit(old.review_date)
            review.setPlaceholderText("YYYY-MM-DD or empty")
            form.addRow("Confidence (0–5)", confidence)
            form.addRow("Notes", notes)
            form.addRow("Review date", review)
            buttons = W.QDialogButtonBox(
                W.QDialogButtonBox.StandardButton.Ok | W.QDialogButtonBox.StandardButton.Cancel
            )
            buttons.accepted.connect(dlg.accept)
            buttons.rejected.connect(dlg.reject)
            form.addRow(buttons)
            if dlg.exec() == W.QDialog.DialogCode.Accepted:
                try:
                    save_review(
                        conn,
                        lesson_id,
                        Review(confidence.value(), notes.toPlainText(), review.text()),
                    )
                except ValueError as exc:
                    W.QMessageBox.warning(self, "Invalid review", str(exc))
        self.refresh()
