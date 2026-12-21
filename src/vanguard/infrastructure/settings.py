"""Local app settings file (theme, last workspace). Outside the workspace DB."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "theme": "light",
    "last_workspace": "real",
}


def load_settings(path: Path) -> dict[str, Any]:
    if not path.exists():
        return dict(DEFAULTS)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return dict(DEFAULTS)
    if not isinstance(data, dict):
        return dict(DEFAULTS)
    out = dict(DEFAULTS)
    theme = data.get("theme", "light")
    if theme not in {"light", "dark"}:
        theme = "light"
    out["theme"] = theme
    last = data.get("last_workspace", "real")
    if last not in {"demo", "real"}:
        last = "real"
    out["last_workspace"] = last
    return out


def save_settings(path: Path, settings: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    current = load_settings(path)
    current.update(settings)
    theme = current.get("theme", "light")
    if theme not in {"light", "dark"}:
        theme = "light"
    current["theme"] = theme
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
