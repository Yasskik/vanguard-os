"""Honest local data-management controls; recovery always creates a separate copy."""

from __future__ import annotations

import shlex
import sqlite3
from pathlib import Path
from typing import Any

from PySide6 import QtCore
from PySide6 import QtWidgets as W

from vanguard.application import maintenance
from vanguard.application.workspaces import Workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.settings import load_settings, save_settings


class SettingsDataPage(W.QWidget):
    theme_requested = QtCore.Signal(str)
    backup_completed = QtCore.Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.paths: AppPaths | None = None
        self.workspace: Workspace | None = None
        self.details: dict[str, Any] = {}
        outer = W.QVBoxLayout(self)
        heading = W.QLabel("Settings & Data")
        heading.setObjectName("plannedTitle")
        outer.addWidget(heading)
        self.notice = W.QLabel("Local files only · no automatic data deletion or external transfer")
        self.notice.setWordWrap(True)
        outer.addWidget(self.notice)
        self.tabs = W.QTabWidget()
        outer.addWidget(self.tabs, 1)
        backup_form = W.QWidget()
        bl = W.QVBoxLayout(backup_form)
        preferences = W.QGroupBox("Preferences")
        form = W.QFormLayout(preferences)
        self.theme = W.QComboBox()
        self.theme.addItems(["light", "dark"])
        self.theme.currentTextChanged.connect(self.theme_requested.emit)
        form.addRow("Theme", self.theme)
        self.daily = W.QCheckBox("Create a local snapshot on first open each UTC day")
        self.daily.toggled.connect(self.save_daily)
        form.addRow(self.daily)
        bl.addWidget(preferences)
        recover = W.QGroupBox("Backup and verified recovery")
        rl = W.QVBoxLayout(recover)
        self.last = W.QLabel("No local snapshot yet")
        self.last.setWordWrap(True)
        rl.addWidget(self.last)
        self.local_btn = W.QPushButton("Create local backup")
        self.external_btn = W.QPushButton("Back up to folder / USB")
        self.restore_btn = W.QPushButton("Verify backup and recover into new folder")
        self.local_btn.clicked.connect(self.backup_local)
        self.external_btn.clicked.connect(self.backup_external)
        self.restore_btn.clicked.connect(self.restore)
        for b in (self.local_btn, self.external_btn, self.restore_btn):
            rl.addWidget(b)
        explain = W.QLabel(
            "Backups contain this workspace's database, referenced documents and reports. "
            "Recovery verifies hashes and integrity into a new data root. The active workspace is never replaced. "
            "Keep an external copy; no automatic pruning or encryption is performed."
        )
        explain.setWordWrap(True)
        rl.addWidget(explain)
        bl.addWidget(recover)
        bl.addStretch(1)
        self.tabs.addTab(backup_form, "Backup & preferences")
        diag = W.QWidget()
        dl = W.QVBoxLayout(diag)
        self.diag_table = W.QTableWidget(0, 2)
        self.diag_table.setHorizontalHeaderLabels(["Diagnostic", "Value"])
        self.diag_table.horizontalHeader().setStretchLastSection(True)
        self.diag_table.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
        refresh = W.QPushButton("Refresh checks")
        refresh.clicked.connect(self.refresh)
        export = W.QPushButton("Export metadata-only JSON")
        export.clicked.connect(self.export)
        dl.addWidget(refresh)
        dl.addWidget(export)
        dl.addWidget(self.diag_table, 1)
        self.tabs.addTab(diag, "Diagnostics")
        audit = W.QWidget()
        al = W.QVBoxLayout(audit)
        al.addWidget(W.QLabel("Latest 100 local audit actions (time and action type only)"))
        self.audit_table = W.QTableWidget(0, 2)
        self.audit_table.setHorizontalHeaderLabels(["UTC time", "Action"])
        self.audit_table.horizontalHeader().setStretchLastSection(True)
        self.audit_table.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
        al.addWidget(self.audit_table)
        self.tabs.addTab(audit, "Audit")

    def set_workspace(self, paths: AppPaths, workspace: Workspace) -> None:
        self.paths, self.workspace = paths, workspace
        settings = load_settings(paths.settings_file())
        self.theme.blockSignals(True)
        self.theme.setCurrentText(settings["theme"])
        self.theme.blockSignals(False)
        self.daily.blockSignals(True)
        self.daily.setChecked(settings["daily_backup"])
        self.daily.blockSignals(False)
        # No repeated full integrity scan on every data change; refresh on demand.
        self.details = {}
        self.diag_table.setRowCount(0)
        self.audit_table.setRowCount(0)
        self.last.setText(
            f"{workspace.kind.capitalize()} workspace · select Refresh checks for snapshot status"
        )

    def refresh(self) -> None:
        if self.paths is None or self.workspace is None:
            return
        try:
            self.details = maintenance.diagnostics(self.paths, self.workspace)
            rows = [
                (k.replace("_", " ").capitalize(), str(v))
                for k, v in self.details.items()
                if k != "counts"
            ]
            rows += [
                (k.replace("_", " ").capitalize(), str(v))
                for k, v in self.details["counts"].items()
            ]
            self._fill(self.diag_table, rows)
            self._fill(self.audit_table, maintenance.recent_actions(self.workspace))
            last = self.details["latest_backup_manifest_time"] or "No local snapshot yet"
            self.last.setText(
                f"{self.workspace.kind.capitalize()} · Latest local snapshot manifest: {last}"
            )
        except (OSError, RuntimeError, sqlite3.Error, ValueError) as exc:
            self.details = {}
            self.notice.setText(f"Diagnostic check failed: {exc}")

    @staticmethod
    def _fill(table: W.QTableWidget, rows: list[tuple[str, str]]) -> None:
        table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                table.setItem(i, j, W.QTableWidgetItem(value))
        table.resizeColumnsToContents()
        table.horizontalHeader().setStretchLastSection(True)

    def save_daily(self, enabled: bool) -> None:
        if self.paths is not None:
            try:
                save_settings(self.paths.settings_file(), {"daily_backup": enabled})
                self.notice.setText("Backup preference saved; takes effect at next workspace open.")
            except OSError as exc:
                self.notice.setText(f"Preference not saved: {exc}")
                self.daily.blockSignals(True)
                self.daily.setChecked(not enabled)
                self.daily.blockSignals(False)

    def perform_backup(self, destination: Path | None = None) -> Path:
        if self.paths is None or self.workspace is None:
            raise RuntimeError("No workspace")
        result = maintenance.backup_workspace(self.paths, self.workspace, destination)
        self.refresh()
        self.backup_completed.emit(
            str(self.details.get("latest_backup_manifest_time") or "No local snapshot yet")
        )
        self.notice.setText(f"Snapshot verified and saved: {result}")
        return result

    def _backup(self, destination: Path | None) -> None:
        try:
            W.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            self.perform_backup(destination)
        except (OSError, RuntimeError, sqlite3.Error, ValueError) as exc:
            self.notice.setText(f"Backup failed; previous data preserved: {exc}")
        finally:
            W.QApplication.restoreOverrideCursor()

    def backup_local(self) -> None:
        self._backup(None)

    def backup_external(self) -> None:
        selected = W.QFileDialog.getExistingDirectory(self, "Select a backup destination")
        if selected:
            self._backup(Path(selected))

    def restore(self) -> None:
        selected = W.QFileDialog.getExistingDirectory(
            self, "Select the snapshot folder containing manifest.json"
        )
        if not selected:
            return
        try:
            manifest = maintenance.preview_backup(Path(selected))
            msg = (
                f"{manifest.workspace_kind.capitalize()} snapshot · {manifest.created_at}\n"
                f"Schema {manifest.schema_version}; {len(manifest.attachments)} referenced files.\n\n"
                "Metadata preview only. Verify and create a separate recovered workspace? "
                "The active workspace will remain unchanged."
            )
            if (
                W.QMessageBox.question(self, "Confirm isolated recovery", msg)
                != W.QMessageBox.StandardButton.Yes
            ):
                return
            parent = W.QFileDialog.getExistingDirectory(
                self, "Select parent folder for a NEW recovered data root"
            )
            if not parent:
                return
            if self.paths and Path(parent).resolve().is_relative_to(self.paths.data_root.resolve()):
                raise ValueError("Choose a parent outside the active data root")
            W.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            try:
                recovered, kind = maintenance.recover_to_new_root(Path(selected), Path(parent))
            finally:
                W.QApplication.restoreOverrideCursor()
            command = f"vanguard-os --data-dir {shlex.quote(str(recovered))} --workspace {kind}"
            W.QApplication.clipboard().setText(command)
            self.notice.setText(
                f"Verified recovery saved to {recovered}. Open in a separate session using: {command}"
            )
            W.QMessageBox.information(
                self,
                "Recovery verified",
                f"Existing workspace unchanged. Open the recovered copy with (copied to clipboard):\n\n{command}",
            )
        except (OSError, RuntimeError, sqlite3.Error, ValueError) as exc:
            self.notice.setText(f"Recovery refused: {exc}")

    def export(self) -> None:
        self.refresh()
        if not self.details:
            return
        path, _ = W.QFileDialog.getSaveFileName(
            self, "Save diagnostics (new file)", "vanguard-diagnostics.json", "JSON (*.json)"
        )
        if path:
            try:
                maintenance.export_diagnostics(Path(path), self.details)
                self.notice.setText("Metadata-only diagnostics saved.")
            except OSError as exc:
                self.notice.setText(f"Diagnostics not saved: {exc}")
