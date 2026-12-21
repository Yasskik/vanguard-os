"""Workspace and data directory path resolution."""

from __future__ import annotations

import os
from pathlib import Path

APP_DIR_NAME = "vanguard-os"


def default_data_root() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / APP_DIR_NAME
    return Path.home() / ".local" / "share" / APP_DIR_NAME


def default_config_root() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / APP_DIR_NAME
    return Path.home() / ".config" / APP_DIR_NAME


class AppPaths:
    """Resolved application paths. Never under the install folder or the repo."""

    def __init__(self, data_root: Path | None = None, config_root: Path | None = None) -> None:
        env_data = os.environ.get("VANGUARD_DATA_DIR")
        self.data_root = Path(data_root or env_data or default_data_root()).expanduser().resolve()
        self.config_root = Path(config_root or default_config_root()).expanduser().resolve()

    def ensure(self) -> None:
        self.data_root.mkdir(parents=True, exist_ok=True)
        self.config_root.mkdir(parents=True, exist_ok=True)
        (self.data_root / "workspaces").mkdir(exist_ok=True)
        (self.data_root / "backups").mkdir(exist_ok=True)

    def workspace_dir(self, kind: str) -> Path:
        if kind not in {"demo", "real"}:
            raise ValueError(f"unknown workspace kind: {kind}")
        return self.data_root / "workspaces" / kind

    def workspace_db(self, kind: str) -> Path:
        return self.workspace_dir(kind) / "workspace.sqlite"

    def workspace_manifest(self, kind: str) -> Path:
        return self.workspace_dir(kind) / "manifest.json"

    def workspace_documents(self, kind: str) -> Path:
        return self.workspace_dir(kind) / "documents"

    def workspace_reports(self, kind: str) -> Path:
        return self.workspace_dir(kind) / "reports"

    def backups_dir(self) -> Path:
        return self.data_root / "backups"

    def settings_file(self) -> Path:
        return self.config_root / "settings.json"
