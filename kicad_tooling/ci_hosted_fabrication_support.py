"""Shared normalization for repeatability checks on KiCad fabrication exports."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path


def normalized_fabrication_artifact_hashes(paths: Iterable[Path]) -> dict[str, str]:
    """Hash a native export set after removing exporter timestamps only."""
    hashes: dict[str, str] = {}
    for path in sorted(paths):
        if not path.is_file():
            continue
        content = path.read_bytes()
        if path.suffix in {".gbr", ".drl"}:
            content = b"\n".join(
                line
                for line in content.splitlines()
                if b"CreationDate" not in line and b"date=" not in line and b" date " not in line
            )
        hashes[path.name] = hashlib.sha256(content).hexdigest()
    return hashes
