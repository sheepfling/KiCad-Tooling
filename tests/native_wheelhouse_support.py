"""Minimal PEP 427 wheel fixtures for native dependency replay tests."""

from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def write_native_test_wheel(
    wheelhouse: Path,
    name: str,
    version: str,
    tag: str = "py3-none-any",
) -> Path:
    """Write a minimal wheel archive with matching distribution and tag metadata."""
    distribution = name.replace("-", "_")
    filename = f"{distribution}-{version}-{tag}.whl"
    metadata_directory = f"{distribution}-{version}.dist-info"
    path = wheelhouse / filename
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(
            f"{metadata_directory}/METADATA",
            f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n\n",
        )
        archive.writestr(
            f"{metadata_directory}/WHEEL",
            f"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: {tag}\n\n",
        )
    return path
