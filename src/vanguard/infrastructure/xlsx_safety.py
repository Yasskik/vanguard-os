"""Bound the ZIP container before any workbook parser receives untrusted XLSX."""

from __future__ import annotations

import stat
import zipfile


class UnsafeWorkbook(ValueError):
    """Malformed, unsupported or excessive archive."""


def validate_xlsx_archive(archive: zipfile.ZipFile, *, max_expanded_bytes: int) -> None:
    entries = archive.infolist()
    if len(entries) > 2000 or sum(i.file_size for i in entries) > max_expanded_bytes:
        raise UnsafeWorkbook("XLSX archive exceeds expanded size or member limit")
    names: set[str] = set()
    for entry in entries:
        name = entry.filename
        parts = name.rstrip("/").split("/")
        low = name.lower()
        if (
            not name
            or any(p in {"", ".", ".."} or "\\" in p or "\x00" in p for p in parts)
            or name in names
            or stat.S_ISLNK(entry.external_attr >> 16)
            or entry.flag_bits & 1
        ):
            raise UnsafeWorkbook("unsafe, encrypted, duplicate or symlinked XLSX member")
        if "vbaproject" in low or low.endswith(".bin"):
            raise UnsafeWorkbook("macro-enabled or binary XLSX part rejected")
        if "externallinks" in low:
            raise UnsafeWorkbook("external workbook links rejected")
        names.add(name)
    if "[Content_Types].xml" not in names:
        raise UnsafeWorkbook("XLSX archive missing content types")
