"""One offline read-only calculation inspector for cards, cells and existing info actions."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from html import escape
from pathlib import Path

from PySide6 import QtCore, QtGui
from PySide6 import QtWidgets as W

from vanguard.domain.engine.trace import FormulaTrace
from vanguard.infrastructure.db import DatabaseError, connect
from vanguard.infrastructure.repositories import trace_repo

TRACE_ROLE = int(QtCore.Qt.ItemDataRole.UserRole) + 71


class FormulaInspector(W.QDialog):
    def __init__(
        self,
        trace: FormulaTrace,
        displayed: str = "",
        parent: W.QWidget | None = None,
        db_path: Path | None = None,
        learn: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.trace = trace
        self.displayed = displayed
        self.db_path = db_path
        self.setWindowTitle("Formula Inspector")
        self.resize(800, 620)
        layout = W.QVBoxLayout(self)
        heading = W.QLabel(f"{trace.metric} · {trace.status.value}")
        heading.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        heading.setStyleSheet("font-weight: 700; font-size: 16px;")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        self.summary = W.QPlainTextEdit(trace.text(displayed))
        self.summary.setReadOnly(True)
        self.summary.setAccessibleName("Exact formula and source explanation")
        self.summary.setMaximumHeight(210)
        layout.addWidget(self.summary)
        self.tree = W.QTreeWidget()
        self.tree.setAccessibleName("Calculation operands and intermediate values")
        self.tree.setHeaderLabels(["Calculation / operand", "Exact value", "Unit"])
        self.tree.setAlternatingRowColors(False)
        self.tree.setSelectionMode(W.QAbstractItemView.SelectionMode.SingleSelection)
        by_id = {node.id: node for node in trace.nodes}

        def add_node(parent_item: W.QTreeWidget | W.QTreeWidgetItem, node_id: str) -> None:
            n = by_id[node_id]
            item = W.QTreeWidgetItem(
                parent_item, [n.label, str(n.value) if n.value is not None else "N/A", n.unit]
            )
            item.setData(0, QtCore.Qt.ItemDataRole.UserRole, node_id)
            item.setToolTip(0, escape(n.expression or n.note or n.label))
            for child in n.children:
                add_node(item, child)

        add_node(self.tree, trace.root)
        self.tree.expandToDepth(1)
        self.tree.resizeColumnToContents(0)
        self.tree.setColumnWidth(0, min(330, self.tree.columnWidth(0)))
        self.tree.setColumnWidth(1, 210)
        layout.addWidget(self.tree, 1)
        self.details = W.QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(112)
        self.details.setAccessibleName("Selected node source details")
        layout.addWidget(self.details)

        def selected() -> None:
            item = self.tree.currentItem()
            if item is not None:
                n = by_id[item.data(0, QtCore.Qt.ItemDataRole.UserRole)]
                self.details.setPlainText(
                    f"{n.operation.value} | {n.as_of or 'Date not captured'}\nExact: {n.value if n.value is not None else 'N/A'} {n.unit}\n"
                    f"{n.expression}\nSource IDs: {', '.join(n.source_ids) or 'Not captured'}\n"
                    f"Source scale: {n.scale} | {n.note}"
                )

        self.tree.currentItemChanged.connect(selected)
        root_item = self.tree.topLevelItem(0)
        if root_item is not None:
            self.tree.setCurrentItem(root_item)
        self.notice = W.QLabel(
            "Live calculation · no historical recalculation. Exact values are stored separately from display rounding."
        )
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.notice)
        actions = W.QHBoxLayout()
        for label, slot in (
            ("Copy trace", self.copy),
            ("Export JSON", self.export),
            ("Archive trace", self.archive),
        ):
            b = W.QPushButton(label)
            b.clicked.connect(slot)
            if label == "Archive trace":
                b.setEnabled(db_path is not None)
            actions.addWidget(b)
        if learn is not None:
            from vanguard.domain.engine.registry import FORMULA_REGISTRY

            if trace.metric in FORMULA_REGISTRY:
                b = W.QPushButton("Learn metric")
                b.clicked.connect(lambda: learn(trace.metric))
                actions.addWidget(b)
        actions.addStretch()
        close = W.QPushButton("Close")
        close.clicked.connect(self.accept)
        actions.addWidget(close)
        layout.addLayout(actions)

    def copy(self) -> None:
        W.QApplication.clipboard().setText(self.trace.text(self.displayed))

    def export(self) -> None:
        dest, _ = W.QFileDialog.getSaveFileName(
            self, "Export exact calculation", "formula-trace.json", "JSON (*.json)"
        )
        if not dest:
            return
        try:
            # Never silently replace another file, even if a symlink was selected.
            with Path(dest).open("x", encoding="utf-8") as file:
                file.write(self.trace.canonical_json())
            self.notice.setText("Exported exact trace JSON.")
        except OSError as exc:
            self.notice.setText(f"Export failed: {exc}")

    def archive(self) -> None:
        if self.db_path is None:
            return
        try:
            conn = connect(self.db_path, create=False)
            try:
                trace_repo.archive(conn, self.trace)
            finally:
                conn.close()
            self.notice.setText(
                f"Stored immutable trace {self.trace.digest[:16]}… in active workspace."
            )
        except (DatabaseError, OSError, sqlite3.Error) as exc:
            self.notice.setText(f"Archive failed: {exc}")


def inspect(
    parent: W.QWidget,
    trace: FormulaTrace,
    displayed: str = "",
    db_path: Path | None = None,
    learn: Callable[[str], None] | None = None,
) -> None:
    FormulaInspector(trace, displayed, parent, db_path, learn).exec()


def bind_cell(item: W.QTableWidgetItem, trace: FormulaTrace) -> None:
    item.setData(TRACE_ROLE, trace)
    prior = item.toolTip()
    item.setToolTip(
        (prior + "\n" if prior else "")
        + "ⓘ Right-click or select and press Ctrl+I to inspect calculation."
    )
    item.setData(QtCore.Qt.ItemDataRole.AccessibleDescriptionRole, "Calculation available: Ctrl+I")


def enable_table_inspector(table: W.QTableWidget, db: Callable[[], Path | None]) -> None:
    if table.findChild(QtGui.QAction, "formulaInspectorAction") is not None:
        return
    action = QtGui.QAction("ⓘ Inspect calculation", table)
    action.setObjectName("formulaInspectorAction")
    action.setShortcut(QtGui.QKeySequence("Ctrl+I"))
    action.setShortcutContext(QtCore.Qt.ShortcutContext.WidgetWithChildrenShortcut)
    table.addAction(action)
    table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.ActionsContextMenu)

    def refresh() -> None:
        item = table.currentItem()
        action.setEnabled(bool(item and isinstance(item.data(TRACE_ROLE), FormulaTrace)))

    def show() -> None:
        item = table.currentItem()
        if item is not None and isinstance(t := item.data(TRACE_ROLE), FormulaTrace):
            inspect(table, t, item.text(), db())

    parent = table.parentWidget()
    layout = parent.layout() if parent is not None else None
    if isinstance(layout, W.QBoxLayout) and layout.indexOf(table) >= 0:
        button = W.QToolButton(parent)
        button.setDefaultAction(action)
        button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        layout.insertWidget(
            layout.indexOf(table), button, alignment=QtCore.Qt.AlignmentFlag.AlignLeft
        )
    table.currentItemChanged.connect(refresh)
    action.triggered.connect(show)
    refresh()


def bind_label(label: W.QLabel, trace: FormulaTrace | None, db: Callable[[], Path | None]) -> None:
    old = label.findChild(QtGui.QAction, "formulaInspectorAction")
    if old is not None:
        label.removeAction(old)
        old.setObjectName("")
        old.deleteLater()
    if trace is None:
        return
    action = QtGui.QAction("ⓘ Inspect calculation", label)
    action.setObjectName("formulaInspectorAction")
    label.addAction(action)
    label.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.ActionsContextMenu)
    action.triggered.connect(lambda: inspect(label, trace, label.text(), db()))
    label.setToolTip(label.toolTip() + "\nⓘ Right-click to inspect calculation.")


def inspect_snapshot(
    parent: W.QWidget,
    conn: sqlite3.Connection,
    kind: str,
    snapshot_id: str,
    expected: list[str] | None,
) -> None:
    """Only show traces that were captured and bound to the selected snapshot."""
    from vanguard.domain.engine.trace import deserialize_trace

    if expected is None:
        W.QMessageBox.information(
            parent,
            "Historical calculation traces",
            "This snapshot predates captured formula traces or has no linked calculations. No historical values will be recalculated.",
        )
        return
    try:
        ids = trace_repo.verify_links(conn, kind, snapshot_id, expected)
        traces = [deserialize_trace(trace_repo.load_payload(conn, digest)) for digest in ids]
    except (DatabaseError, ValueError, sqlite3.Error) as exc:
        W.QMessageBox.warning(parent, "Trace integrity failure", str(exc))
        return
    if not traces:
        W.QMessageBox.information(
            parent, "Historical calculation traces", "No captured calculations in this snapshot."
        )
        return
    dialog = W.QDialog(parent)
    dialog.setWindowTitle("Frozen calculation traces")
    dialog.resize(650, 400)
    layout = W.QVBoxLayout(dialog)
    label = W.QLabel("Immutable snapshot — values and status as captured, not current market data.")
    label.setWordWrap(True)
    layout.addWidget(label)
    choices = W.QListWidget()
    for trace in traces:
        choices.addItem(
            f"{trace.metric} · {trace.as_of} · {trace.status.value} · {trace.digest[:10]}"
        )
    layout.addWidget(choices)
    choices.setCurrentRow(0)

    def show() -> None:
        if choices.currentRow() >= 0:
            inspect(dialog, traces[choices.currentRow()])

    btn = W.QPushButton("ⓘ Inspect frozen calculation")
    btn.clicked.connect(show)
    choices.itemDoubleClicked.connect(show)
    layout.addWidget(btn)
    dialog.exec()
