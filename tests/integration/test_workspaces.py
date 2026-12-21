"""Demo/real separation, sample mode, theme persistence."""

from __future__ import annotations

from pathlib import Path

from vanguard.application.health import build_health
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.settings import load_settings, save_settings


def test_demo_and_real_are_separate(tmp_path: Path) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    demo = open_or_create_workspace(paths, "demo")
    real = open_or_create_workspace(paths, "real")
    assert demo.sample_mode is True
    assert real.sample_mode is False
    assert demo.db_path != real.db_path
    assert demo.manifest.workspace_id != real.manifest.workspace_id
    d_health = build_health(paths, demo)
    r_health = build_health(paths, real)
    assert d_health.counts["source_documents"] >= 1
    assert r_health.counts["source_documents"] == 0


def test_theme_persists(tmp_path: Path) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    paths.ensure()
    save_settings(paths.settings_file(), {"theme": "dark", "last_workspace": "demo"})
    loaded = load_settings(paths.settings_file())
    assert loaded["theme"] == "dark"
    assert loaded["last_workspace"] == "demo"


def test_invalid_theme_falls_back_to_light(tmp_path: Path) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    paths.ensure()
    paths.settings_file().write_text('{"theme": "neon", "last_workspace": "nope"}')
    loaded = load_settings(paths.settings_file())
    assert loaded["theme"] == "light"
    assert loaded["last_workspace"] == "real"
