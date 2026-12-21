"""Overview tab: real workspace counts and health only. No invented metrics."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from vanguard.application.health import HealthReport
from vanguard.application.workspaces import Workspace


class OverviewPage(QtWidgets.QWidget):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.title = QtWidgets.QLabel("Overview")
        self.title.setObjectName("sectionTitle")
        self.badge_note = QtWidgets.QLabel("")
        self.badge_note.setObjectName("muted")
        self.body = QtWidgets.QLabel()
        self.body.setWordWrap(True)
        self.body.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.health = QtWidgets.QLabel()
        self.health.setObjectName("healthOk")
        self.health.setWordWrap(True)
        self.onboarding = QtWidgets.QLabel()
        self.onboarding.setObjectName("muted")
        self.onboarding.setWordWrap(True)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(self.badge_note)
        layout.addWidget(self.body)
        layout.addWidget(self.health)
        layout.addWidget(self.onboarding)
        layout.addStretch(1)

    def show_report(self, workspace: Workspace, report: HealthReport) -> None:
        if workspace.sample_mode:
            self.badge_note.setText(
                "SAMPLE MODE — this is the demo workspace with synthetic placeholders only."
            )
        else:
            self.badge_note.setText("Real workspace — no invented research metrics.")

        counts = report.counts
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

        if report.integrity == "ok" and report.foreign_keys == 1:
            self.health.setObjectName("healthOk")
            self.health.setText(
                f"Health: integrity {report.integrity}; foreign_keys={report.foreign_keys}"
            )
        else:
            self.health.setObjectName("healthBad")
            self.health.setText(
                f"Health: integrity {report.integrity}; foreign_keys={report.foreign_keys}"
            )
        self.health.style().unpolish(self.health)
        self.health.style().polish(self.health)

        if report.kind == "real" and counts.get("source_documents", 0) == 0:
            self.onboarding.setText(
                "This real workspace is empty. Use Settings & Data (later levels) to add "
                "companies and sources. Level 01 only provides the shell and storage."
            )
        elif report.kind == "demo":
            self.onboarding.setText(
                "Demo workspace is isolated from your real data. Switch to Real to work "
                "in an empty private workspace."
            )
        else:
            self.onboarding.setText("")
