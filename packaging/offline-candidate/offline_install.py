#!/usr/bin/env python3
"""Private per-user offline VANGUARD installer. Standard library only.

Run from a verified bundle extracted to a directory. No system changes or data
migration, no network sources, and no removal of an existing research workspace.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

VERSION = "0.10.0rc1"
SCHEMA = 12
MARKER = "VANGUARD OS private offline installer v1"
RELEASE_RE = re.compile(r"[0-9][A-Za-z0-9.]*-[a-f0-9]{12}")
BUNDLE = Path(__file__).absolute().parent


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def no_symlinks(path: Path) -> None:
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"Symlinked path refused: {path}")


def atomic_text(path: Path, text: str, mode: int = 0o600) -> None:
    no_symlinks(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".vanguard-", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        tmp.chmod(mode)
        tmp.replace(path)
        # Flush the directory entry too where supported.
        dirfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        tmp.unlink(missing_ok=True)


def verify_bundle(bundle: Path) -> dict[str, Any]:
    no_symlinks(bundle)
    manifest_path = bundle / "manifest.json"
    no_symlinks(manifest_path)
    if not manifest_path.is_file() or manifest_path.stat().st_size > 4_000_000:
        raise ValueError("Bundle manifest missing or too large")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (
        not isinstance(manifest, dict)
        or manifest.get("version") != VERSION
        or manifest.get("schema") != SCHEMA
    ):
        raise ValueError("Bundle version/schema mismatch")
    required = manifest.get("minimum_free_bytes")
    if type(required) is not int or required < 1_500 * 1024**2:
        raise ValueError("Invalid bundle disk requirement")
    files = manifest.get("files")
    if not isinstance(files, dict) or not files or len(files) > 10_000:
        raise ValueError("Malformed bundle file manifest")
    actual: set[str] = set()
    for path in bundle.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Bundle contains symlink: {path.name}")
        if path.is_file():
            rel = path.relative_to(bundle).as_posix()
            if rel != "manifest.json":
                actual.add(rel)
        elif not path.is_dir():
            raise ValueError("Unexpected non-regular entry in bundle")
    if actual != set(files):
        raise ValueError("Bundle file set does not match manifest")
    for rel, expected in files.items():
        p = Path(rel)
        if p.is_absolute() or ".." in p.parts or not re.fullmatch(r"[a-f0-9]{64}", str(expected)):
            raise ValueError("Invalid bundle manifest entry")
        if digest(bundle / p) != expected:
            raise ValueError(f"Bundle file SHA-256 mismatch: {rel}")
    return manifest


def preflight() -> dict[str, str]:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("Candidate supports only Linux x86_64")
    if not (3, 11) <= sys.version_info[:2] < (3, 16):
        raise ValueError("Requires CPython 3.11–3.15 (3.13 verified on build host)")
    if sys.implementation.name != "cpython":
        raise ValueError("CPython required")
    libc = os.confstr("CS_GNU_LIBC_VERSION") or ""
    if not re.fullmatch(r"glibc [0-9]+\.[0-9]+", libc) or tuple(
        map(int, libc.split()[1].split("."))
    ) < (2, 34):
        raise ValueError("Requires glibc >= 2.34")
    return {
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "glibc": libc,
        "session": os.environ.get("XDG_SESSION_TYPE", "unknown"),
    }


class Layout:
    def __init__(self, home: Path, desktop_home: Path) -> None:
        self.home = home.absolute()
        self.root = self.home / ".local" / "opt" / "vanguard-os"
        self.launcher = self.home / ".local" / "bin" / "vanguard-os"
        self.desktop = desktop_home.absolute() / "applications" / "vanguard-os.desktop"
        self.state = self.root / "active.json"
        self.release_dir = self.root / "releases"
        self.marker = self.root / "OWNER-INSTALLER"

    def check(self, create: bool = False) -> None:
        for path in (
            self.root,
            self.launcher,
            self.desktop,
            self.state,
            self.release_dir,
            self.marker,
        ):
            no_symlinks(path)
        # Never allow custom XDG roots that alias the managed application root.
        for value in (
            os.environ.get("XDG_DATA_HOME"),
            os.environ.get("XDG_CONFIG_HOME"),
            os.environ.get("VANGUARD_DATA_DIR"),
            str(self.home / ".local/share"),
            str(self.home / ".config"),
            str(self.desktop.parent),
        ):
            if value and Path(value).absolute().resolve().is_relative_to(self.root.resolve()):
                raise ValueError("Data/config directory overlaps the installation root")
        if self.root.exists() and (
            not self.marker.is_file() or self.marker.read_text() != MARKER + "\n"
        ):
            raise ValueError(
                "Existing installation directory not owned by this installer; refusing overwrite"
            )
        for path, content in (
            (self.launcher, self.launcher_text()),
            (self.desktop, self.desktop_text()),
        ):
            if path.exists() and (not path.is_file() or path.read_text() != content):
                raise ValueError(
                    f"Existing unrelated launcher/desktop entry: {path}; move it explicitly first"
                )
        if create and not self.root.exists():
            self.root.mkdir(parents=True, mode=0o700, exist_ok=False)
            atomic_text(self.marker, MARKER + "\n")

    def launcher_text(self) -> str:
        # Fixed path to a stdlib launcher within the private application root.
        return (
            "#!/bin/sh\n# "
            + MARKER
            + "\nexec "
            + shlex.quote("/usr/bin/python3")
            + " -I "
            + shlex.quote(str(self.root / "launch.py"))
            + ' "$@"\n'
        )

    def desktop_text(self) -> str:
        # Desktop Exec quoting uses literal double quotes and backslash escaping.
        path = (
            str(self.launcher)
            .replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("`", "\\`")
            .replace("$", "\\$")
        )
        if any(c in path for c in ("\n", "\r", "%")):
            raise ValueError("Unsupported characters in launcher path")
        return (
            "[Desktop Entry]\nType=Application\nName=VANGUARD OS\n"
            "Comment=Offline financial research workstation\n"
            f'Exec="{path}"\nTerminal=false\nCategories=Office;Finance;\n'
        )

    def read_state(self) -> dict[str, str | None]:
        if not self.state.exists():
            return {"current": None, "previous": None}
        data = json.loads(self.state.read_text())
        if not isinstance(data, dict) or set(data) != {"current", "previous"}:
            raise ValueError("Invalid active release state")
        for key in ("current", "previous"):
            val = data[key]
            if val is not None and (not isinstance(val, str) or not RELEASE_RE.fullmatch(val)):
                raise ValueError("Invalid active release identifier")
        return data

    def checked_release(self, name: str, *, require_python: bool = True) -> Path:
        if not RELEASE_RE.fullmatch(name):
            raise ValueError("Invalid release identifier")
        release = self.release_dir / name
        no_symlinks(release)
        metadata = release / "release.json"
        no_symlinks(metadata)
        data = json.loads(metadata.read_text())
        if (
            not isinstance(data, dict)
            or data.get("schema") != SCHEMA
            or data.get("marker") != MARKER
        ):
            raise ValueError("Release marker or schema incompatible; no unsafe rollback")
        if require_python and not (release / "venv/bin/python").is_file():
            raise ValueError("Release Python unavailable; reinstall from the bundle")
        return release


LAUNCH_SOURCE = """#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path
root = Path(__file__).resolve().parent
state = json.loads((root / "active.json").read_text())
name = state.get("current")
if not isinstance(name, str) or not re.fullmatch(r"[0-9][A-Za-z0-9.]*-[a-f0-9]{12}", name):
    raise SystemExit("VANGUARD is not active. Reinstall or roll back from the offline bundle.")
release = root / "releases" / name
if release.is_symlink() or release.parent.is_symlink():
    raise SystemExit("Unsafe release path")
python = release / "venv/bin/python"
if not python.is_file():
    raise SystemExit("VANGUARD Python missing; reinstall from the offline bundle.")
os.execv(str(python), [str(python), "-I", "-m", "vanguard", *sys.argv[1:]])
"""


def install(bundle: Path, layout: Layout) -> Path:
    manifest = verify_bundle(bundle)
    preflight()
    layout.check(create=True)
    previous = layout.read_state()["current"]
    if previous:
        layout.checked_release(previous, require_python=False)
    # Allow staging plus retained previous copy. Estimate is deliberately conservative.
    required = int(manifest["minimum_free_bytes"])
    if shutil.disk_usage(layout.root).free < required:
        raise ValueError(f"Insufficient free space; need {required // 1024**2} MiB")
    layout.release_dir.mkdir(mode=0o700, exist_ok=True)
    release_id = VERSION + "-" + uuid.uuid4().hex[:12]
    release = layout.release_dir / release_id
    release.mkdir(mode=0o700)
    committed = False
    try:
        venv = release / "venv"
        subprocess.run([sys.executable, "-I", "-m", "venv", "--without-pip", str(venv)], check=True)
        py = venv / "bin/python"
        wheels = bundle / "wheelhouse"
        bootstrap = list(wheels.glob("pip-*-py3-none-any.whl"))
        if len(bootstrap) != 1:
            raise ValueError("Exactly one verified pip bootstrap wheel required")
        # Bootstrap from wheel only; no installation of pip into application environment.
        code = "import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('pip',run_name='__main__')"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PIP_", "PYTHON"))}
        env["PIP_CONFIG_FILE"] = os.devnull
        subprocess.run(
            [
                str(py),
                "-I",
                "-c",
                code,
                str(bootstrap[0]),
                "--isolated",
                "--disable-pip-version-check",
                "--no-cache-dir",
                "install",
                "--no-index",
                "--find-links",
                str(wheels),
                "--require-hashes",
                "--only-binary=:all:",
                "-r",
                str(bundle / "runtime.lock"),
            ],
            check=True,
            env=env,
            timeout=600,
        )
        shutil.copytree(bundle / "app", release / "app")
        site = Path(
            subprocess.check_output(
                [str(py), "-I", "-c", "import sysconfig;print(sysconfig.get_paths()['purelib'])"],
                text=True,
            ).strip()
        )
        if not site.resolve().is_relative_to(venv.resolve()):
            raise ValueError("Unsafe venv site-packages path")
        atomic_text(site / "vanguard.pth", str(release / "app") + "\n")
        # All smoke writes are disposable, including config, backups, and documents.
        with tempfile.TemporaryDirectory(prefix="vanguard-install-smoke-") as tmp:
            smoke_env = dict(
                env,
                QT_QPA_PLATFORM="offscreen",
                XDG_CONFIG_HOME=tmp + "/config",
                XDG_DATA_HOME=tmp + "/xdg",
                VANGUARD_DATA_DIR=tmp + "/data",
            )
            subprocess.run(
                [str(py), "-I", "-m", "vanguard", "--workspace", "demo", "--smoke"],
                check=True,
                env=smoke_env,
                timeout=180,
            )
        atomic_text(
            release / "release.json",
            json.dumps(
                {
                    "marker": MARKER,
                    "version": VERSION,
                    "schema": SCHEMA,
                    "manifest_sha256": digest(bundle / "manifest.json"),
                }
            )
            + "\n",
        )
        atomic_text(layout.root / "launch.py", LAUNCH_SOURCE, 0o700)
        atomic_text(layout.launcher, layout.launcher_text(), 0o700)
        atomic_text(layout.desktop, layout.desktop_text(), 0o644)
        atomic_text(layout.state, json.dumps({"current": release_id, "previous": previous}) + "\n")
        committed = True
        print(f"Installed and activated: {release}\nUser application: {layout.launcher}")
        return release
    finally:
        if not committed:
            # Do not delete a release if state was already replaced before an fsync failure.
            try:
                active = layout.read_state()["current"]
            except (OSError, ValueError):
                active = release_id  # fail safe: retain for manual inspection
            if active != release_id:
                shutil.rmtree(release, ignore_errors=True)


def rollback(layout: Layout) -> None:
    layout.check()
    state = layout.read_state()
    previous = state["previous"]
    if not previous:
        raise ValueError("No previous installation retained")
    release = layout.checked_release(previous)
    subprocess.run(
        [str(release / "venv/bin/python"), "-I", "-m", "vanguard", "--version"],
        check=True,
        timeout=30,
    )
    atomic_text(layout.launcher, layout.launcher_text(), 0o700)
    atomic_text(layout.desktop, layout.desktop_text(), 0o644)
    atomic_text(
        layout.state, json.dumps({"current": previous, "previous": state["current"]}) + "\n"
    )
    print("Previous installed release activated. Research data untouched.")


def uninstall(layout: Layout) -> None:
    layout.check()
    state = layout.read_state()
    if not layout.root.exists():
        print("No managed installation")
        return
    atomic_text(
        layout.state,
        json.dumps({"current": None, "previous": state["current"] or state["previous"]}) + "\n",
    )
    # Remove only verified launcher files; deliberately retain release directories.
    layout.launcher.unlink(missing_ok=True)
    layout.desktop.unlink(missing_ok=True)
    print(
        f"Deactivated and removed launcher. Research data untouched. Retained app files: {layout.root}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["preflight", "verify", "install", "rollback", "uninstall"]
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=Path.home(),
        help="explicit alternate home for isolated testing",
    )
    parser.add_argument(
        "--desktop-home", type=Path, default=None, help="override XDG desktop entry root"
    )
    args = parser.parse_args()
    desktop = args.desktop_home or (
        Path(os.environ["XDG_DATA_HOME"])
        if "XDG_DATA_HOME" in os.environ
        else args.home / ".local/share"
    )
    layout = Layout(args.home, desktop)
    try:
        if args.command == "preflight":
            print(json.dumps(preflight(), indent=2))
        elif args.command == "verify":
            verify_bundle(BUNDLE)
            print("Bundle hashes verified")
        elif args.command == "install":
            install(BUNDLE, layout)
        elif args.command == "rollback":
            rollback(layout)
        else:
            uninstall(layout)
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"VANGUARD installer stopped safely: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
