"""Workspace manifest: id, kind, schema/app versions, created time."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from vanguard import __version__
from vanguard.infrastructure.migrations import SCHEMA_VERSION


@dataclass
class WorkspaceManifest:
    workspace_id: str
    kind: str  # demo | real
    schema_version: int
    app_version: str
    created_at: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, ensure_ascii=False) + "\n"

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> WorkspaceManifest:
        kind = str(data.get("kind", ""))
        if kind not in {"demo", "real"}:
            raise ValueError(f"invalid workspace kind: {kind!r}")
        return cls(
            workspace_id=str(data["workspace_id"]),
            kind=kind,
            schema_version=int(str(data["schema_version"])),
            app_version=str(data["app_version"]),
            created_at=str(data["created_at"]),
        )


def new_manifest(kind: str) -> WorkspaceManifest:
    if kind not in {"demo", "real"}:
        raise ValueError(f"invalid workspace kind: {kind}")
    return WorkspaceManifest(
        workspace_id=str(uuid.uuid4()),
        kind=kind,
        schema_version=SCHEMA_VERSION,
        app_version=__version__,
        created_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def write_manifest(path: Path, manifest: WorkspaceManifest) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".manifest-", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(manifest.to_json())
            handle.flush()
            os.fsync(handle.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def read_manifest(path: Path) -> WorkspaceManifest:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError("manifest must be a JSON object")
    return WorkspaceManifest.from_dict(data)
