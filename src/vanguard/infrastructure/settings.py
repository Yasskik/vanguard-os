"""Local app settings file (theme, last workspace). Outside the workspace DB."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "theme": "light",
    "last_workspace": "real",
    "daily_backup": False,
}


def load_settings(path: Path) -> dict[str, Any]:
    if not path.exists():
        return dict(DEFAULTS)
    try:
        if path.stat().st_size > 65536:
            return dict(DEFAULTS)
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return dict(DEFAULTS)
    if not isinstance(data, dict):
        return dict(DEFAULTS)
    out = dict(DEFAULTS)
    theme = data.get("theme", "light")
    if not isinstance(theme, str) or theme not in {"light", "dark"}:
        theme = "light"
    out["theme"] = theme
    last = data.get("last_workspace", "real")
    if not isinstance(last, str) or last not in {"demo", "real"}:
        last = "real"
    out["last_workspace"] = last
    out["daily_backup"] = data.get("daily_backup") is True
    return out


def save_settings(path: Path, settings: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    current = load_settings(path)
    current.update(settings)
    theme = current.get("theme", "light")
    if not isinstance(theme, str) or theme not in {"light", "dark"}:
        theme = "light"
    current["theme"] = theme
    current["daily_backup"] = current.get("daily_backup") is True
    # Unique file prevents following a predictable settings.tmp symlink.
    fd, name = tempfile.mkstemp(prefix=".settings-", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(current, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
