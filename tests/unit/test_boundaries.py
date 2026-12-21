"""Import boundary checks: domain has no Qt/sqlite3; src never imports spikes."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "vanguard"
DOMAIN = SRC / "domain"


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module.split(".")[0])
    return names


def test_domain_has_no_qt_or_sqlite() -> None:
    forbidden = {"PySide6", "shiboken6", "sqlite3", "spikes"}
    for path in DOMAIN.rglob("*.py"):
        found = forbidden.intersection(_imports(path))
        assert not found, f"{path} imports {found}"


def test_src_never_imports_spikes() -> None:
    for path in SRC.rglob("*.py"):
        for name in _imports(path):
            assert name != "spikes", f"{path} imports spikes"
            assert not name.startswith("spike_"), f"{path} imports {name}"
