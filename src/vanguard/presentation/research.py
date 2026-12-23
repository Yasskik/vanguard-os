"""One honest, versioned authoring surface for all five research types."""

from __future__ import annotations

from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from PySide6 import QtCore
from PySide6 import QtWidgets as W

from vanguard.application import research as svc
from vanguard.domain.research import (
    DIRECTIONS,
    KINDS,
    TEMPLATES,
    VERDICTS,
    EvidenceRef,
    ThesisInput,
)
from vanguard.infrastructure.db import connect, transaction
from vanguard.infrastructure.repositories import research_repo as repo
from vanguard.presentation.formula_inspector import inspect_snapshot
from vanguard.presentation.market import _button, _combo, _table


class ThesisPage(W.QWidget):
    changed = QtCore.Signal()

    def __init__(self) -> None:
        super().__init__()
        self.db: Path | None = None
        self.workspace_dir: Path | None = None
        self.thesis_id: str | None = None
        self.current: repo.Version | None = None
        self.refs: list[EvidenceRef] = []
        self.choices: list[svc.EvidenceOption] = []
        self.sample = False
        self._loading = False
        root = W.QVBoxLayout(self)
        heading = W.QLabel("Research workbench")
        heading.setObjectName("sectionTitle")
        root.addWidget(heading)
        self.context = W.QLabel("Select a local subject")
        self.context.setWordWrap(True)
        root.addWidget(self.context)
        header = W.QHBoxLayout()
        self.kind = _combo([(x.title(), x) for x in KINDS])
        self.subject = W.QComboBox()
        self.subject.setMinimumContentsLength(12)
        self.subject.setSizeAdjustPolicy(
            W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        header.addWidget(self.kind)
        header.addWidget(self.subject, 1)
        header.addWidget(_button("New thesis", self.new))
        root.addLayout(header)
        history = W.QHBoxLayout()
        self.history = W.QComboBox()
        self.history.setMinimumContentsLength(12)
        self.history.setSizeAdjustPolicy(
            W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        history.addWidget(self.history, 1)
        history.addWidget(_button("Load version", self.load_selected))
        history.addWidget(_button("ⓘ Saved traces", self.inspect_saved_traces))
        history.addWidget(_button("Export saved", self.export_dialog))
        root.addLayout(history)
        self.tabs = W.QTabWidget()
        root.addWidget(self.tabs, 1)
        form = W.QWidget()
        layout = W.QFormLayout(form)
        self.fields: dict[str, W.QLineEdit] = {}
        for key, label in (
            ("title", "Title"),
            ("author", "Analyst"),
            ("coverage_date", "Coverage date"),
            ("review_date", "Review date"),
            ("revision_reason", "Revision reason"),
        ):
            field = W.QLineEdit()
            self.fields[key] = field
            layout.addRow(label, field)
        self.verdict = _combo([(x, x) for x in VERDICTS])
        layout.addRow("Owner verdict", self.verdict)
        self.sections: dict[str, W.QPlainTextEdit] = {}
        self.section_labels: dict[str, W.QLabel] = {}
        for key, label in (
            ("thesis", "Executive thesis"),
            ("section1", "Business"),
            ("section2", "Analysis"),
            ("section3", "Models"),
            ("conclusion", "Conclusion"),
            ("limitations", "Limitations"),
            ("triggers", "Review triggers"),
        ):
            section = W.QPlainTextEdit()
            section.setMinimumHeight(78)
            section.setMaximumHeight(125)
            lab = W.QLabel(label)
            lab.setWordWrap(True)
            self.sections[key] = section
            self.section_labels[key] = lab
            layout.addRow(lab, section)
        scroll = W.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(form)
        self.tabs.addTab(scroll, "Author")
        evidence = W.QWidget()
        el = W.QVBoxLayout(evidence)
        self.available = W.QComboBox()
        self.available.setSizeAdjustPolicy(
            W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.available.setMinimumContentsLength(14)
        el.addWidget(W.QLabel("Selected subject's existing local records"))
        el.addWidget(self.available)
        er = W.QHBoxLayout()
        self.direction = _combo([(x, x) for x in DIRECTIONS])
        self.note = W.QLineEdit()
        self.note.setPlaceholderText("Evidence rationale")
        er.addWidget(self.direction)
        er.addWidget(self.note, 1)
        er.addWidget(_button("Attach", self.attach))
        el.addLayout(er)
        self.attached = _table(["Type", "Record ID", "Role", "Rationale"])
        self.attached.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        self.attached.horizontalHeader().setSectionResizeMode(
            1, W.QHeaderView.ResizeMode.ResizeToContents
        )
        self.attached.horizontalHeader().setSectionResizeMode(3, W.QHeaderView.ResizeMode.Stretch)
        el.addWidget(self.attached, 1)
        el.addWidget(_button("Remove selected", self.remove))
        self.tabs.addTab(evidence, "Evidence")
        self.preview = W.QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.tabs.addTab(self.preview, "Review")
        actions = W.QHBoxLayout()
        actions.addWidget(_button("Preview", self.preview_current))
        actions.addWidget(_button("PDF preview", self.pdf_preview))
        actions.addWidget(_button("Save draft", lambda: self.save(True)))
        actions.addWidget(_button("Freeze review", lambda: self.save(False)))
        root.addLayout(actions)
        self.message = W.QLabel("")
        self.message.setWordWrap(True)
        root.addWidget(self.message)
        self.kind.currentIndexChanged.connect(self.load_subjects)
        self.subject.currentIndexChanged.connect(self.subject_changed)
        self.new()

    def set_workspace(self, db: Path, workspace_dir: Path, sample: bool) -> None:
        switched = self.db != db
        self.db = db
        self.workspace_dir = workspace_dir
        self.sample = sample
        if switched:
            self.new()
            self.load_subjects()
        else:
            self.load_evidence()
        self.refresh_history()

    def new(self) -> None:
        self.thesis_id = None
        self.current = None
        self.refs = []
        for field in self.fields.values():
            field.clear()
        for section in self.sections.values():
            section.clear()
        self.fields["coverage_date"].setText(date.today().isoformat())
        self.fields["review_date"].setText((date.today() + timedelta(days=30)).isoformat())
        self.verdict.setCurrentIndex(0)
        self.preview.clear()
        self.update_refs()
        self.message.setText("Unsaved thesis. Select a subject and attach evidence.")
        self.tabs.setCurrentIndex(0)

    def load_subjects(self, *_: object) -> None:
        if self.db is None:
            return
        old = self.subject.currentData()
        kind = str(self.kind.currentData())
        with closing(connect(self.db, create=False)) as conn:
            choices = svc.subjects(conn, kind)
        self.subject.blockSignals(True)
        self.subject.clear()
        for s in choices:
            self.subject.addItem(s.label, s.id)
        index = self.subject.findData(old)
        if index >= 0:
            self.subject.setCurrentIndex(index)
        self.subject.blockSignals(False)
        for key, label in zip(("section1", "section2", "section3"), TEMPLATES[kind], strict=True):
            self.section_labels[key].setText(label)
        self.subject_changed()

    def subject_changed(self, *_: object) -> None:
        if self._loading or self.db is None:
            return
        self.thesis_id = None
        self.current = None
        self.refs = []
        self.update_refs()
        self.load_evidence()
        self.context.setText(
            ("DEMO · synthetic research only" if self.sample else "ACTUAL · private local research")
            + " · "
            + self.subject.currentText()
        )

    def load_evidence(self) -> None:
        if self.db is None:
            return
        with closing(connect(self.db, create=False)) as conn:
            self.choices = svc.options(
                conn, str(self.kind.currentData()), str(self.subject.currentData() or "")
            )
        self.available.clear()
        for c in self.choices:
            self.available.addItem(c.label, c.record_id)
        if not self.choices:
            self.message.setText(
                "No evidence available. Create a sourced record or run a model in the relevant module."
            )

    def update_refs(self) -> None:
        self.attached.setRowCount(len(self.refs))
        for i, r in enumerate(self.refs):
            for j, text in enumerate((r.kind, r.record_id, r.direction, r.note)):
                item = W.QTableWidgetItem(text)
                item.setToolTip(text)
                self.attached.setItem(i, j, item)

    def attach(self) -> None:
        ix = self.available.currentIndex()
        if not 0 <= ix < len(self.choices):
            return
        c = self.choices[ix]
        if len(self.refs) >= 30 or any(
            x.kind == c.kind and x.record_id == c.record_id for x in self.refs
        ):
            self.message.setText("Already attached, or selection limit reached.")
            return
        self.refs.append(
            EvidenceRef(c.kind, c.record_id, str(self.direction.currentData()), self.note.text())
        )
        self.note.clear()
        self.update_refs()

    def remove(self) -> None:
        row = self.attached.currentRow()
        if 0 <= row < len(self.refs):
            self.refs.pop(row)
            self.update_refs()

    def input(self) -> ThesisInput:
        return ThesisInput(
            kind=str(self.kind.currentData()),
            subject_id=str(self.subject.currentData() or ""),
            title=self.fields["title"].text(),
            author=self.fields["author"].text(),
            coverage_date=self.fields["coverage_date"].text(),
            review_date=self.fields["review_date"].text(),
            revision_reason=self.fields["revision_reason"].text(),
            verdict=str(self.verdict.currentData()),
            evidence=tuple(self.refs),
            thesis=self.sections["thesis"].toPlainText(),
            section1=self.sections["section1"].toPlainText(),
            section2=self.sections["section2"].toPlainText(),
            section3=self.sections["section3"].toPlainText(),
            conclusion=self.sections["conclusion"].toPlainText(),
            limitations=self.sections["limitations"].toPlainText(),
            triggers=self.sections["triggers"].toPlainText(),
        )

    def show_review(self, data: dict[str, Any]) -> None:
        text = [
            f"{data['workspace_kind'].upper()} · {data['status']}",
            data["input"]["title"],
            data["subject"]["label"],
            f"Coverage {data['input']['coverage_date']} · Owner verdict {data['input']['verdict']}",
            "",
            data["input"]["thesis"],
            "",
            "Quality warnings",
        ]
        text.extend(data["warnings"] or ["No additional warnings"])
        text.extend(["", "Evidence"])
        for e in data["evidence"]:
            text.append(
                f"{e['ref']['direction']} · {e['ref']['kind']} · {e['ref']['record_id']} · {e['status']}"
            )
            text.extend(e["warnings"])
        text.append("\n" + data["disclosure"])
        self.preview.setPlainText("\n".join(text))
        self.tabs.setCurrentIndex(2)

    def preview_current(self) -> None:
        if self.db is None:
            return
        try:
            with closing(connect(self.db, create=False)) as conn:
                data = svc.preview(conn, self.input(), draft=True)
            self.show_review(data)
            self.message.setText(
                "Draft preview. Freeze review validates required fields and critical evidence."
            )
        except (ValueError, ArithmeticError) as exc:
            self.message.setText(str(exc))

    def pdf_preview(self) -> None:
        if self.db is None:
            return
        try:
            from PySide6.QtPdf import QPdfDocument
            from PySide6.QtPdfWidgets import QPdfView

            from vanguard.infrastructure.research_pdf import pdf_bytes

            with closing(connect(self.db, create=False)) as conn:
                data = svc.preview(conn, self.input(), draft=True)
            body = repo.canonical(data)
            inp = self.input()
            v = repo.Version(
                "PREVIEW",
                "PREVIEW",
                0,
                inp.coverage_date,
                inp.review_date,
                inp.title,
                "Draft",
                body,
                repo.digest(body.encode()),
                repo.now(),
            )
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "preview.pdf"
                path.write_bytes(pdf_bytes(v))
                dlg = W.QDialog(self)
                dlg.setWindowTitle("Draft research PDF preview (not saved)")
                dlg.resize(850, 720)
                layout = W.QVBoxLayout(dlg)
                doc = QPdfDocument(dlg)
                if doc.load(str(path)) != QPdfDocument.Error.None_:
                    raise ValueError("PDF preview could not be opened")
                view = QPdfView(dlg)
                view.setDocument(doc)
                view.setPageMode(QPdfView.PageMode.MultiPage)
                view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
                layout.addWidget(view)
                layout.addWidget(_button("Close preview", dlg.accept))
                dlg.exec()
                doc.close()
        except (ValueError, OSError) as exc:
            self.message.setText(str(exc))

    def save(self, draft: bool) -> None:
        if self.db is None:
            return
        if not draft:
            answer = W.QMessageBox.question(
                self,
                "Freeze immutable review",
                "Freeze the selected evidence and your own verdict into a new local report version? This cannot be edited in place.",
            )
            if answer != W.QMessageBox.StandardButton.Yes:
                return
        try:
            with closing(connect(self.db, create=False)) as conn, transaction(conn):
                v = svc.save_version(conn, self.input(), draft=draft, thesis_id=self.thesis_id)
                svc.freeze_artifacts(conn, v)
            self.current = v
            self.thesis_id = v.thesis_id
            self.show_review(v.data())
            self.fields["revision_reason"].clear()
            self.message.setText(
                f"Saved immutable v{v.version_no} · {v.status}. Export saved copies the exact original bytes."
            )
            self.refresh_history()
            self.history.setCurrentIndex(self.history.findData(v.id))
            self.changed.emit()
        except (ValueError, ArithmeticError, OSError) as exc:
            self.message.setText(str(exc))

    def refresh_history(self) -> None:
        if self.db is None:
            return
        prev = self.history.currentData()
        with closing(connect(self.db, create=False)) as conn:
            items = repo.versions(conn)
        self.history.clear()
        for v in items:
            self.history.addItem(f"{v.title} · v{v.version_no} · {v.status}", v.id)
        ix = self.history.findData(prev)
        if ix >= 0:
            self.history.setCurrentIndex(ix)

    def load_subject(self, kind: str, subject_id: str) -> None:
        ix = self.kind.findData(kind)
        if ix >= 0:
            self.kind.setCurrentIndex(ix)
        ix = self.subject.findData(subject_id)
        if ix >= 0:
            self.subject.setCurrentIndex(ix)

    def load_version(self, version_id: str) -> None:
        if self.db is None:
            return
        try:
            with closing(connect(self.db, create=False)) as conn:
                v = repo.get(conn, version_id)
            d = v.data()
            i: Any = d["input"]
            self._loading = True
            self.load_subject(i["kind"], i["subject_id"])
            self._loading = False
            self.load_evidence()
            self.refs = [EvidenceRef(**ref) for ref in i["evidence"]]
            self.update_refs()
            for key, field in self.fields.items():
                field.setText(i[key])
            for key, section in self.sections.items():
                section.setPlainText(i[key])
            self.fields["revision_reason"].clear()
            self.verdict.setCurrentIndex(self.verdict.findData(i["verdict"]))
            self.current = v
            self.thesis_id = v.thesis_id
            self.show_review(d)
            self.context.setText(("DEMO" if self.sample else "ACTUAL") + " · preserved version")
            self.message.setText(
                "Loaded frozen version. Editing and saving requires a revision reason and creates a new version."
            )
        except ValueError as exc:
            self.message.setText(str(exc))

    def inspect_saved_traces(self) -> None:
        if self.db is not None and self.history.currentData():
            with closing(connect(self.db, create=False)) as conn:
                v = repo.get(conn, str(self.history.currentData()))
                inspect_snapshot(
                    self, conn, "research", v.id, v.data().get("formula_trace_digests")
                )

    def load_selected(self) -> None:
        if self.history.currentData():
            self.load_version(str(self.history.currentData()))

    def export_dialog(self) -> None:
        if self.db is None or not self.history.currentData():
            self.message.setText("Save or select a version first.")
            return
        directory = W.QFileDialog.getExistingDirectory(
            self, "Copy immutable report bundle", str(self.workspace_dir or Path.home())
        )
        if not directory:
            return
        try:
            with closing(connect(self.db, create=False)) as conn:
                v = repo.get(conn, str(self.history.currentData()))
                target = svc.export_bundle(conn, v, Path(directory))
            self.message.setText(f"Exported original PDF, CSV, JSON and hash manifest: {target}")
        except (ValueError, OSError) as exc:
            self.message.setText(str(exc))
