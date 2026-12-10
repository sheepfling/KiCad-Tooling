"""Typed requests for preparing native container dependencies."""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import model_validator

from .model_primitives import (
    Digest,
    NonEmptyText,
    PositiveCount,
    RepositoryPath,
    StrictModel,
    TemplateVersion,
)


class NativeDependencyPreparationRequest(StrictModel):
    """Select a project checkout, digest-pinned image, and ignored output path."""

    root: Path
    image: NonEmptyText
    output: Path


class NativePythonIdentity(StrictModel):
    """Python ABI observed inside the digest-pinned native image."""

    version: TemplateVersion
    implementation: Literal["cpython"]
    soabi: NonEmptyText
    machine: Literal["x86_64"]
    wheel_abi: NonEmptyText

    @model_validator(mode="after")
    def validate_wheel_abi(self) -> NativePythonIdentity:
        major, minor, _ = self.version.split(".")
        if major != "3" or int(minor) < 11:
            raise ValueError("Native tooling requires CPython 3.11 or newer")
        expected_abi = f"cp{major}{minor}"
        if self.wheel_abi != expected_abi:
            raise ValueError("Wheel ABI does not match the observed CPython version")
        if not self.soabi.startswith(f"cpython-{major}{minor}-"):
            raise ValueError("SOABI does not match the observed CPython version")
        if "x86_64" not in self.soabi:
            raise ValueError("SOABI does not match the native image architecture")
        return self


class NativeRuntimePackage(StrictModel):
    """One installed distribution identity from the native site-packages overlay."""

    name: NonEmptyText
    version: NonEmptyText

    @model_validator(mode="after")
    def require_canonical_distribution_name(self) -> NativeRuntimePackage:
        if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", self.name) is None:
            raise ValueError("Runtime package name must be normalized")
        if any(character.isspace() for character in self.version):
            raise ValueError("Runtime package version must not contain whitespace")
        return self


MAX_NATIVE_WHEELHOUSE_BYTES = 64 * 1024 * 1024


class NativeRuntimeWheel(StrictModel):
    """One hash-bound wheel selected for the captured CPython target."""

    name: NonEmptyText
    version: NonEmptyText
    filename: NonEmptyText
    sha256: Digest
    size_bytes: PositiveCount
    tags: tuple[NonEmptyText, ...]

    @model_validator(mode="after")
    def validate_wheel_identity(self) -> NativeRuntimeWheel:
        if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", self.name) is None:
            raise ValueError("Wheel distribution name must be normalized")
        if any(character.isspace() for character in self.version):
            raise ValueError("Wheel distribution version must not contain whitespace")
        if (
            PurePosixPath(self.filename).name != self.filename
            or "\\" in self.filename
            or not self.filename.endswith(".whl")
        ):
            raise ValueError("Wheel filename must be a plain .whl filename")
        if not self.tags or self.tags != tuple(sorted(set(self.tags))):
            raise ValueError("Wheel tags must be non-empty, unique, and sorted")
        if any(tag.count("-") != 2 or any(c.isspace() for c in tag) for tag in self.tags):
            raise ValueError("Wheel tags must use Python-ABI-platform form")
        return self


class NativeDependencyReplay(StrictModel):
    """Hash-complete offline package inputs retained beside a native report."""

    wheelhouse_relative_path: Literal["wheelhouse"] = "wheelhouse"
    requirements_sha256: Digest
    requirements_size_bytes: PositiveCount
    pip_version: NonEmptyText
    wheels: tuple[NativeRuntimeWheel, ...]
    total_size_bytes: PositiveCount

    @model_validator(mode="after")
    def validate_replay_inventory(self) -> NativeDependencyReplay:
        names = tuple(wheel.name for wheel in self.wheels)
        sort_keys = tuple((wheel.name, wheel.version, wheel.filename) for wheel in self.wheels)
        if not self.wheels or sort_keys != tuple(sorted(sort_keys)):
            raise ValueError("Replay wheels must be non-empty and sorted by package identity")
        if len(set(names)) != len(names):
            raise ValueError("Replay wheel inventory must contain one wheel per distribution")
        expected_size = self.requirements_size_bytes + sum(
            wheel.size_bytes for wheel in self.wheels
        )
        if self.total_size_bytes != expected_size:
            raise ValueError("Replay wheelhouse byte count does not match its inventory")
        if self.total_size_bytes > MAX_NATIVE_WHEELHOUSE_BYTES:
            raise ValueError("Replay wheelhouse exceeds the 64 MiB size limit")
        return self


class NativeRuntimeEnvironmentReceipt(StrictModel):
    """Compact identity for the Python overlay used by a container verification."""

    schema_version: Literal["1", "2"] = "1"
    image: NonEmptyText
    platform: Literal["linux/amd64"]
    python: NativePythonIdentity
    system_site_packages: Literal[True]
    venv_configuration_sha256: Digest
    site_packages_path: RepositoryPath
    site_packages_file_count: PositiveCount
    site_packages_sha256: Digest
    packages: tuple[NativeRuntimePackage, ...]
    tooling_tree_sha256: Digest
    dependency_replay: NativeDependencyReplay | None = None

    @model_validator(mode="after")
    def validate_environment_identity(self) -> NativeRuntimeEnvironmentReceipt:
        if re.fullmatch(r"[^@\s]+@sha256:[a-f0-9]{64}", self.image) is None:
            raise ValueError("Native environment image must be digest-pinned")
        path = PurePosixPath(self.site_packages_path)
        if (
            "\\" in self.site_packages_path
            or path.is_absolute()
            or path.as_posix() != self.site_packages_path
            or any(part in {"", ".", ".."} for part in path.parts)
        ):
            raise ValueError("Site-packages path must be a normalized relative POSIX path")
        package_names = tuple(package.name for package in self.packages)
        if package_names != tuple(sorted(set(package_names))):
            raise ValueError("Runtime packages must be unique and sorted by normalized name")
        if "kicad-team-tooling" not in package_names:
            raise ValueError("Runtime package inventory must include kicad-team-tooling")
        if self.schema_version == "1" and self.dependency_replay is not None:
            raise ValueError("Schema-1 runtime receipts cannot claim dependency replay")
        if self.schema_version == "2" and self.dependency_replay is None:
            raise ValueError("Schema-2 runtime receipts require dependency replay evidence")
        if self.dependency_replay is not None:
            wheel_packages = tuple(
                (wheel.name, wheel.version) for wheel in self.dependency_replay.wheels
            )
            overlay_packages = tuple(
                (package.name, package.version)
                for package in self.packages
                if package.name != "kicad-team-tooling"
            )
            if wheel_packages != overlay_packages:
                raise ValueError(
                    "Replay wheels must exactly match the installed dependency overlay"
                )
        return self
