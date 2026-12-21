"""Overview tab: real workspace counts and health only. No invented metrics.

Private Bank layout (Direction A): serif heading with health label, sample/real note,
four symmetrical KPI tiles, and two cards ("Workspace details", "Storage health").
"""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from vanguard.application.health import HealthReport
from vanguard.application.workspaces import Workspace
from vanguard.presentation.command_center import CommandCenter

NARROW_WIDTH = 760  # content width below which tiles go 2x2 and cards stack


def _hline(name: str = "rowRule") -> QtWidgets.QFrame:
    line = QtWidgets.QFrame()
    line.setObjectName(name)
    line.setFixedHeight(1)
    return line


def _restyle(widget: QtWidgets.QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)


class KpiTile(QtWidgets.QFrame):
    def __init__(self, label: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("kpiTile")
        self.caption = QtWidgets.QLabel(label.upper())
        self.caption.setObjectName("kpiLabel")
        self.caption.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.caption.setWordWrap(True)
        self.value = QtWidgets.QLabel("0")
        self.value.setObjectName("kpiValue")
        self.value.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(2)
        lay.addWidget(self.caption)
        lay.addWidget(self.value)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed
        )


class OverviewPage(QtWidgets.QWidget):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("overviewPage")
        self.theme_name = "light"
        self._narrow: bool | None = None

        self.title = QtWidgets.QLabel("Overview")
        self.title.setObjectName("sectionTitle")

        # Health label (top right of the heading row)
        self.health = QtWidgets.QLabel()
        self.health.setObjectName("healthPill")
        self.health.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.health_sub = QtWidgets.QLabel()
        self.health_sub.setObjectName("healthSub")
        self.health_sub.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)

        head = QtWidgets.QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.addWidget(self.title, 0, QtCore.Qt.AlignmentFlag.AlignBottom)
        head.addStretch(1)
        hp = QtWidgets.QVBoxLayout()
        hp.setSpacing(3)
        hp.addWidget(self.health, 0, QtCore.Qt.AlignmentFlag.AlignRight)
        hp.addWidget(self.health_sub)
        head.addLayout(hp)

        # Sample / real note. badge_note keeps the full original sentence (compatibility).
        self.note_frame = QtWidgets.QFrame()
        self.note_frame.setObjectName("sampleNote")
        self.note_label = QtWidgets.QLabel("SAMPLE MODE")
        self.note_label.setObjectName("sampleNoteLabel")
        self.note_text = QtWidgets.QLabel()
        self.note_text.setObjectName("sampleNoteText")
        self.note_text.setWordWrap(True)
        self.badge_note = QtWidgets.QLabel("")
        self.badge_note.setObjectName("muted")
        self.badge_note.hide()
        nl = QtWidgets.QHBoxLayout(self.note_frame)
        nl.setContentsMargins(14, 9, 14, 9)
        nl.setSpacing(12)
        nl.addWidget(self.note_label, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
        nl.addWidget(self.note_text, 1)

        # KPI tiles
        self.kpi_issuers = KpiTile("Issuers")
        self.kpi_sources = KpiTile("Source documents")
        self.kpi_facts = KpiTile("Statement facts")
        self.kpi_audit = KpiTile("Audit events")
        self.kpis = [self.kpi_issuers, self.kpi_sources, self.kpi_facts, self.kpi_audit]
        self.kpi_grid = QtWidgets.QGridLayout()
        self.kpi_grid.setSpacing(14)

        # Cards
        self.details_card = QtWidgets.QFrame()
        self.details_card.setObjectName("card")
        dl = QtWidgets.QVBoxLayout(self.details_card)
        dl.setContentsMargins(20, 14, 20, 16)
        dl.setSpacing(0)
        dt = QtWidgets.QLabel("Workspace details")
        dt.setObjectName("cardTitle")
        dl.addWidget(dt)
        dl.addSpacing(4)
        self.v_kind = QtWidgets.QLabel()
        self.v_id = QtWidgets.QLabel()
        self.v_id.setObjectName("kvMono")
        self.v_schema = QtWidgets.QLabel()
        self.v_backup = QtWidgets.QLabel()
        rows = [
            ("Workspace kind", self.v_kind, False),
            ("Workspace id", self.v_id, True),
            ("Schema version", self.v_schema, False),
            ("Last backup", self.v_backup, False),
        ]
        for i, (k, v, stack) in enumerate(rows):
            dl.addLayout(self._kv_row(k, v, stack))
            if i < len(rows) - 1:
                dl.addWidget(_hline())
        dl.addStretch(1)

        self.health_card = QtWidgets.QFrame()
        self.health_card.setObjectName("card")
        hl = QtWidgets.QVBoxLayout(self.health_card)
        hl.setContentsMargins(20, 14, 20, 16)
        hl.setSpacing(0)
        ht = QtWidgets.QLabel("Storage health")
        ht.setObjectName("cardTitle")
        hl.addWidget(ht)
        hl.addSpacing(4)
        self.v_integrity = QtWidgets.QLabel()
        self.v_fk = QtWidgets.QLabel()
        self.v_conn = QtWidgets.QLabel("Offline, local only")
        hrows = [
            ("Integrity check", self.v_integrity),
            ("Foreign keys", self.v_fk),
            ("Connection", self.v_conn),
        ]
        for i, (k, v) in enumerate(hrows):
            hl.addLayout(self._kv_row(k, v, False))
            if i < len(hrows) - 1:
                hl.addWidget(_hline())
        hl.addSpacing(10)
        note_box = QtWidgets.QFrame()
        note_box.setObjectName("noteBox")
        nb = QtWidgets.QHBoxLayout(note_box)
        nb.setContentsMargins(12, 8, 12, 8)
        self.onboarding = QtWidgets.QLabel()
        self.onboarding.setObjectName("noteText")
        self.onboarding.setWordWrap(True)
        nb.addWidget(self.onboarding)
        self.note_box = note_box
        hl.addWidget(note_box)
        hl.addStretch(1)

        self.cards_grid = QtWidgets.QGridLayout()
        self.cards_grid.setSpacing(14)

        # body: plain-text summary kept for compatibility and copy/paste.
        self.body = QtWidgets.QLabel()
        self.body.setWordWrap(True)
        self.body.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body.hide()

        content = QtWidgets.QWidget()
        content.setObjectName("overviewPage")
        cl = QtWidgets.QVBoxLayout(content)
        cl.setContentsMargins(26, 20, 26, 22)
        cl.setSpacing(0)
        cl.addLayout(head)
        cl.addSpacing(12)
        cl.addWidget(_hline("headRule"))
        cl.addSpacing(16)
        cl.addWidget(self.note_frame)
        cl.addSpacing(16)
        cl.addLayout(self.kpi_grid)
        cl.addSpacing(14)
        self.command_center = CommandCenter()
        cl.addWidget(self.command_center)
        cl.addSpacing(14)
        cl.addLayout(self.cards_grid)
        cl.addWidget(self.badge_note)
        cl.addWidget(self.body)
        cl.addStretch(1)

        self.scroll_area = QtWidgets.QScrollArea()
        self.scroll_area.setObjectName("overviewScroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.scroll_area.setWidget(content)

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.scroll_area)
        self._arrange(False)

    @staticmethod
    def _kv_row(key: str, value: QtWidgets.QLabel, stack: bool) -> QtWidgets.QLayout:
        k = QtWidgets.QLabel(key)
        k.setObjectName("kvKey")
        if value.objectName() == "":
            value.setObjectName("kvValue")
        value.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        if stack:
            col = QtWidgets.QVBoxLayout()
            col.setContentsMargins(0, 8, 0, 8)
            col.setSpacing(3)
            col.addWidget(k)
            col.addWidget(value)
            return col
        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 8, 0, 8)
        row.addWidget(k)
        row.addStretch(1)
        row.addWidget(value)
        return row

    def _arrange(self, narrow: bool) -> None:
        if self._narrow == narrow:
            return
        self._narrow = narrow
        for w in self.kpis:
            self.kpi_grid.removeWidget(w)
        for card in (self.details_card, self.health_card):
            self.cards_grid.removeWidget(card)
        if narrow:
            for i, w in enumerate(self.kpis):
                self.kpi_grid.addWidget(w, i // 2, i % 2)
            self.cards_grid.addWidget(self.details_card, 0, 0)
            self.cards_grid.addWidget(self.health_card, 1, 0)
            self.cards_grid.setColumnStretch(1, 0)
        else:
            for i, w in enumerate(self.kpis):
                self.kpi_grid.addWidget(w, 0, i)
            self.cards_grid.addWidget(self.details_card, 0, 0)
            self.cards_grid.addWidget(self.health_card, 0, 1)
            self.cards_grid.setColumnStretch(0, 1)
            self.cards_grid.setColumnStretch(1, 1)
        for c in range(4):
            # In the 2x2 arrangement only columns 0 and 1 hold tiles; columns 2 and 3
            # must not keep a stretch, or the tiles only take half the width.
            self.kpi_grid.setColumnStretch(c, 0 if (narrow and c >= 2) else 1)

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        super().resizeEvent(event)
        self._arrange(self.width() < NARROW_WIDTH)

    def set_theme(self, name: str) -> None:
        self.theme_name = name

    def show_report(self, workspace: Workspace, report: HealthReport) -> None:
        if workspace.sample_mode:
            self.badge_note.setText(
                "SAMPLE MODE — this is the demo workspace with synthetic placeholders only."
            )
            self.note_label.setText("SAMPLE MODE")
            self.note_text.setText("This is the demo workspace with synthetic placeholders only.")
            self.note_frame.setObjectName("sampleNote")
        else:
            self.badge_note.setText("Real workspace — no invented research metrics.")
            self.note_label.setText("REAL WORKSPACE")
            self.note_text.setText("No invented research metrics.")
            self.note_frame.setObjectName("realNote")
        _restyle(self.note_frame)

        self.command_center.set_workspace(workspace.db_path, workspace.sample_mode)
        counts = report.counts
        self.kpi_issuers.value.setText(str(counts.get("issuers", 0)))
        self.kpi_sources.value.setText(str(counts.get("source_documents", 0)))
        self.kpi_facts.value.setText(str(counts.get("facts", 0)))
        self.kpi_audit.value.setText(str(counts.get("audit_events", 0)))

        self.v_kind.setText(report.kind.capitalize())
        self.v_id.setText(report.workspace_id)
        self.v_schema.setText(str(report.schema_version))
        self.v_backup.setText(report.last_backup or "No backup yet")

        lines = [
            f"Workspace kind: {report.kind}",
            f"Workspace id: {report.workspace_id}",
            f"Schema version: {report.schema_version}",
            f"Source documents: {counts.get('source_documents', 0)}",
            f"Audit events: {counts.get('audit_events', 0)}",
            f"Settings rows: {counts.get('settings', 0)}",
            f"Last backup: {report.last_backup or 'No backup yet'}",
        ]
        self.body.setText("\n".join(lines))

        healthy = report.integrity == "ok" and report.foreign_keys == 1
        self.health.setObjectName("healthPill" if healthy else "healthPillBad")
        self.health.setText(f"{'✓' if healthy else '✕'}  Health: integrity {report.integrity}")
        _restyle(self.health)
        self.health_sub.setText(f"foreign_keys = {report.foreign_keys}")

        self.v_integrity.setObjectName("okValue" if report.integrity == "ok" else "badValue")
        self.v_integrity.setText(f"{'✓' if report.integrity == 'ok' else '✕'}  {report.integrity}")
        _restyle(self.v_integrity)
        fk_ok = report.foreign_keys == 1
        self.v_fk.setObjectName("okValue" if fk_ok else "badValue")
        self.v_fk.setText(
            f"✓  {report.foreign_keys} (enforced)" if fk_ok else f"✕  {report.foreign_keys} (off)"
        )
        _restyle(self.v_fk)

        if report.kind == "real" and counts.get("source_documents", 0) == 0:
            self.onboarding.setText(
                "This real workspace is empty. Use Companies and Data Desk to add "
                "companies and verified sources."
            )
            self.note_box.show()
        elif report.kind == "demo":
            self.onboarding.setText(
                "Demo workspace is isolated from your real data. Switch to Real to work "
                "in an empty private workspace."
            )
            self.note_box.show()
        else:
            self.onboarding.setText("")
            self.note_box.hide()
