"""Capture and verify hash-locked wheels for native runtime replay."""

from __future__ import annotations

import hashlib
import os
import re
import stat
from email.parser import BytesParser
from email.policy import default
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from .contracts import FileFingerprint, file_fingerprint, read_regular_bytes
from .native_dependency_models import (
    MAX_NATIVE_WHEELHOUSE_BYTES,
    NativeDependencyReplay,
    NativeRuntimeWheel,
)

_REQUIREMENTS_NAME = "requirements.txt"
_MAX_REQUIREMENTS_BYTES = 1_048_576


def _wheel_filename_tags(filename: str) -> tuple[str, ...]:
    stem = filename.removesuffix(".whl")
    try:
        _, python_tags, abi_tags, platform_tags = stem.rsplit("-", 3)
    except ValueError as exc:
        raise ValueError(f"Wheel filename has no PEP 425 tags: {filename}") from exc
    return tuple(
        sorted(
            {
                f"{python}-{abi}-{platform}"
                for python in python_tags.split(".")
                for abi in abi_tags.split(".")
                for platform in platform_tags.split(".")
            }
        )
    )


def _wheel_record(
    filename: str,
    content: bytes,
    stat_result: os.stat_result,
) -> NativeRuntimeWheel:
    try:
        with ZipFile(BytesIO(content)) as wheel:
            names = tuple(wheel.namelist())
            metadata_paths = tuple(name for name in names if name.endswith(".dist-info/METADATA"))
            if len(metadata_paths) != 1:
                raise ValueError("Wheel must contain exactly one dist-info/METADATA")
            metadata_path = metadata_paths[0]
            wheel_path = metadata_path.removesuffix("METADATA") + "WHEEL"
            if names.count(wheel_path) != 1:
                raise ValueError("Wheel must contain one WHEEL file beside its metadata")
            metadata = BytesParser(policy=default).parsebytes(wheel.read(metadata_path))
            wheel_metadata = BytesParser(policy=default).parsebytes(wheel.read(wheel_path))
    except (BadZipFile, OSError, KeyError) as exc:
        raise ValueError(f"Wheel archive is invalid: {filename}") from exc

    name = metadata.get("Name")
    version = metadata.get("Version")
    if not name or not version:
        raise ValueError(f"Wheel metadata lacks its distribution identity: {filename}")
    normalized_name = re.sub(r"[-_.]+", "-", name).lower()
    tags = tuple(sorted(set(wheel_metadata.get_all("Tag", ()))))
    filename_tags = _wheel_filename_tags(filename)
    if tags != filename_tags:
        raise ValueError(f"Wheel metadata tags do not match its filename: {filename}")
    return NativeRuntimeWheel(
        name=normalized_name,
        version=version,
        filename=filename,
        sha256=hashlib.sha256(content).hexdigest(),
        size_bytes=stat_result.st_size,
        tags=tags,
    )


def _directory_entries(
    wheelhouse: Path,
    *,
    allow_requirements: bool,
) -> tuple[tuple[Path, str, FileFingerprint], ...]:
    state = wheelhouse.lstat()
    if not stat.S_ISDIR(state.st_mode):
        raise ValueError("Native wheelhouse must be a regular directory")
    entries: list[tuple[Path, str, FileFingerprint]] = []
    total_bytes = 0
    for path in sorted(wheelhouse.iterdir(), key=lambda item: item.name):
        item_state = path.lstat()
        if not stat.S_ISREG(item_state.st_mode):
            raise ValueError(f"Native wheelhouse contains a symlink or non-file: {path.name}")
        if path.name.endswith(".whl"):
            total_bytes += item_state.st_size
        elif allow_requirements and path.name == _REQUIREMENTS_NAME:
            if item_state.st_size > _MAX_REQUIREMENTS_BYTES:
                raise ValueError("Native dependency lock exceeds the 1 MiB size limit")
            total_bytes += item_state.st_size
        else:
            raise ValueError(f"Native wheelhouse contains an unregistered file: {path.name}")
        if total_bytes > MAX_NATIVE_WHEELHOUSE_BYTES:
            raise ValueError("Native wheelhouse exceeds the 64 MiB size limit")
        entries.append((path, path.name, file_fingerprint(item_state)))
    if not any(name.endswith(".whl") for _, name, _ in entries):
        raise ValueError("Native wheelhouse contains no wheels")
    if allow_requirements and _REQUIREMENTS_NAME not in {name for _, name, _ in entries}:
        raise ValueError("Native wheelhouse is missing requirements.txt")
    return tuple(entries)


def _capture_wheels(
    wheelhouse: Path,
    *,
    allow_requirements: bool,
) -> tuple[tuple[NativeRuntimeWheel, ...], bytes | None]:
    before = _directory_entries(wheelhouse, allow_requirements=allow_requirements)
    wheels: list[NativeRuntimeWheel] = []
    requirements: bytes | None = None
    for path, name, expected in before:
        maximum = MAX_NATIVE_WHEELHOUSE_BYTES if name.endswith(".whl") else _MAX_REQUIREMENTS_BYTES
        captured = read_regular_bytes(path, maximum=maximum)
        if file_fingerprint(captured.stat_result) != expected:
            raise ValueError(f"Native wheelhouse file changed while captured: {name}")
        if name == _REQUIREMENTS_NAME:
            requirements = captured.content
        else:
            wheels.append(_wheel_record(name, captured.content, captured.stat_result))
    after = _directory_entries(wheelhouse, allow_requirements=allow_requirements)
    if before != after:
        raise ValueError("Native wheelhouse changed while captured")
    inventory = tuple(sorted(wheels, key=lambda wheel: (wheel.name, wheel.version, wheel.filename)))
    if len({wheel.name for wheel in inventory}) != len(inventory):
        raise ValueError("Native wheelhouse contains multiple wheels for one distribution")
    return inventory, requirements


def _requirements_bytes(wheels: tuple[NativeRuntimeWheel, ...]) -> bytes:
    rows = tuple(f"{wheel.name}=={wheel.version} --hash=sha256:{wheel.sha256}" for wheel in wheels)
    return ("\n".join(rows) + "\n").encode("utf-8")


def write_native_dependency_replay(
    wheelhouse: Path,
    pip_version: str,
) -> NativeDependencyReplay:
    """Write a hash-pinned lock from the exact wheels selected by pip download."""
    wheels, _ = _capture_wheels(wheelhouse, allow_requirements=False)
    requirements = _requirements_bytes(wheels)
    requirements_path = wheelhouse / _REQUIREMENTS_NAME
    with requirements_path.open("xb") as stream:
        stream.write(requirements)
    verified_wheels, verified_requirements = _capture_wheels(
        wheelhouse,
        allow_requirements=True,
    )
    if verified_wheels != wheels or verified_requirements != requirements:
        raise ValueError("Native dependency wheelhouse changed while its lock was written")
    return NativeDependencyReplay(
        wheelhouse_relative_path="wheelhouse",
        requirements_sha256=hashlib.sha256(requirements).hexdigest(),
        requirements_size_bytes=len(requirements),
        pip_version=pip_version,
        wheels=wheels,
        total_size_bytes=len(requirements) + sum(wheel.size_bytes for wheel in wheels),
    )


def verify_native_dependency_replay(
    environment_root: Path,
    expected: NativeDependencyReplay,
) -> NativeDependencyReplay:
    """Recheck the exact wheel and lock files named by a runtime receipt."""
    wheelhouse = environment_root / expected.wheelhouse_relative_path
    wheels, requirements = _capture_wheels(wheelhouse, allow_requirements=True)
    if requirements is None:
        raise ValueError("Native wheelhouse is missing requirements.txt")
    if requirements != _requirements_bytes(wheels):
        raise ValueError("Native dependency lock does not match the captured wheel inventory")
    observed = NativeDependencyReplay(
        wheelhouse_relative_path=expected.wheelhouse_relative_path,
        requirements_sha256=hashlib.sha256(requirements).hexdigest(),
        requirements_size_bytes=len(requirements),
        pip_version=expected.pip_version,
        wheels=wheels,
        total_size_bytes=len(requirements) + sum(wheel.size_bytes for wheel in wheels),
    )
    if observed != expected:
        raise ValueError("Native dependency wheelhouse changed after its receipt was captured")
    return observed
