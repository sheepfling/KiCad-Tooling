"""Bind project verification summaries to source and retained stage files."""

from __future__ import annotations

import hashlib
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import MappingProxyType
from typing import Literal, TypeAlias

from pydantic import ConfigDict, model_validator

from .artifact_access import read_regular_bytes
from .contracts import parse_model_text, repo_path, write_model
from .evidence import digest
from .model_primitives import Digest, RepositoryPath, StrictModel
from .native_dependency_models import NativeRuntimeEnvironmentReceipt
from .native_dependency_wheelhouse import verify_native_dependency_replay
from .repository import checkout_input_hashes
from .source_state_models import (
    SerializedPathDigestInventory,
    SourceHashInventory,
    freeze_path_digest_inventory,
)

ArtifactStage = Literal[
    "journal",
    "portable",
    "runner-readiness",
    "dependency-command",
    "native-runtime",
    "native",
    "design-lint",
    "electrical",
    "diagnosis",
    "operation",
    "legacy",
]

_ROOT_OUTPUT_STAGES: Mapping[str, ArtifactStage] = MappingProxyType(
    {
        "run.json": "journal",
        "events.log": "journal",
        "verification.txt": "journal",
        "portable.json": "portable",
        "doctor.json": "runner-readiness",
        "dependency-command.json": "dependency-command",
        "runtime-environment.json": "native-runtime",
        "native-command.json": "native",
        "native.json": "native",
        "design-lint.json": "design-lint",
        "electrical.json": "electrical",
        "diagnosis.json": "diagnosis",
        "diagnosis.txt": "diagnosis",
        "error.txt": "operation",
    }
)


def _relative_artifact_path(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if (
        not value
        or "\\" in value
        or path.is_absolute()
        or PureWindowsPath(value).drive
        or path.as_posix() != value
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise ValueError("Verification artifact path must be a normalized relative POSIX path")
    return path


def _stage_for_path(value: str) -> ArtifactStage | None:
    path = _relative_artifact_path(value)
    if len(path.parts) == 1:
        return _ROOT_OUTPUT_STAGES.get(path.name)
    if path.parts[:2] == ("policy-deps", "wheelhouse"):
        return "native-runtime"
    if path.parts[0] == "native":
        return "native"
    if path.parts[0] == "electrical":
        return "electrical"
    return None


class VerificationArtifact(StrictModel):
    """One retained output, owned by a verification stage and bound by its digest."""

    stage: ArtifactStage
    path: RepositoryPath
    sha256: Digest

    @model_validator(mode="after")
    def require_registered_stage_path(self) -> VerificationArtifact:
        _relative_artifact_path(self.path)
        if self.stage != "legacy" and _stage_for_path(self.path) != self.stage:
            raise ValueError("Verification artifact path is not registered to its stage")
        return self


class _VerificationOutputManifestHeader(StrictModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: Literal["1", "2"]


class _VerificationOutputManifestBase(StrictModel):
    report_sha256: Digest
    source_stable: bool
    source_hashes: SerializedPathDigestInventory

    @model_validator(mode="after")
    def freeze_source_inventory(self) -> _VerificationOutputManifestBase:
        if not self.source_hashes:
            raise ValueError("Verification manifest requires a non-empty source inventory")
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        return self

    @property
    def artifact_entries(self) -> tuple[VerificationArtifact, ...]:
        raise NotImplementedError

    def artifact_digest(self, path: RepositoryPath) -> Digest | None:
        """Return the recorded digest for one receipt-relative path."""
        return next(
            (artifact.sha256 for artifact in self.artifact_entries if artifact.path == path),
            None,
        )

    def require_journal_files(self) -> None:
        paths = {artifact.path for artifact in self.artifact_entries}
        if not {"verification.txt", "run.json", "events.log"} <= paths:
            raise ValueError("Verification manifest must bind its journal outputs")


class VerificationOutputManifest(_VerificationOutputManifestBase):
    """Schema-2 source snapshot and typed index of registered verification outputs."""

    schema_version: Literal["2"] = "2"
    artifacts: tuple[VerificationArtifact, ...]

    @property
    def artifact_entries(self) -> tuple[VerificationArtifact, ...]:
        return self.artifacts

    @model_validator(mode="after")
    def validate_stage_artifacts(self) -> VerificationOutputManifest:
        paths = tuple(artifact.path for artifact in self.artifacts)
        if not self.artifacts:
            raise ValueError("Verification manifest requires at least one artifact")
        if any(artifact.stage == "legacy" for artifact in self.artifacts):
            raise ValueError("Schema-2 verification artifacts must name a registered stage")
        if len(set(paths)) != len(paths):
            raise ValueError("Verification artifact paths must be unique")
        if paths != tuple(sorted(paths)):
            raise ValueError("Verification artifacts must be sorted by path")
        self.require_journal_files()
        if len(self.artifacts) > 2000:
            raise ValueError("Verification output inventory exceeds the 2000-artifact limit")
        return self


class LegacyVerificationOutputManifest(_VerificationOutputManifestBase):
    """Schema-1 reader retaining its original flat path-to-digest artifact map."""

    schema_version: Literal["1"] = "1"
    artifacts_sha256: SerializedPathDigestInventory

    @property
    def artifact_entries(self) -> tuple[VerificationArtifact, ...]:
        return tuple(
            VerificationArtifact(stage="legacy", path=path, sha256=sha256)
            for path, sha256 in self.artifacts_sha256.items()
        )

    @model_validator(mode="after")
    def freeze_and_validate_legacy_artifacts(self) -> LegacyVerificationOutputManifest:
        if not self.artifacts_sha256:
            raise ValueError("Legacy verification manifest requires artifacts")
        object.__setattr__(
            self,
            "artifacts_sha256",
            freeze_path_digest_inventory(self.artifacts_sha256),
        )
        self.require_journal_files()
        return self


ReadableVerificationOutputManifest: TypeAlias = (
    LegacyVerificationOutputManifest | VerificationOutputManifest
)


@dataclass(frozen=True, slots=True)
class VerificationOutputManifestCapture:
    """Selected manifest path, parsed receipt, exact bytes, and their digest."""

    path: Path
    manifest: ReadableVerificationOutputManifest
    content: bytes
    sha256: Digest

    def __post_init__(self) -> None:
        if self.path.name != "verification-artifacts.json":
            raise ValueError("Verification manifest capture has an unexpected source path")
        if hashlib.sha256(self.content).hexdigest() != self.sha256:
            raise ValueError("Verification manifest capture digest does not match its bytes")


class VerificationOutputManifestReadState(StrEnum):
    """Named outcome of reading a report-bound verification manifest."""

    LOADED = "LOADED"
    MISSING = "MISSING"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class VerificationOutputManifestRead:
    """Typed manifest read outcome with state-specific payload invariants."""

    status: VerificationOutputManifestReadState
    capture: VerificationOutputManifestCapture | None = None
    detail: str | None = None

    def __post_init__(self) -> None:
        if self.status is VerificationOutputManifestReadState.LOADED:
            if self.capture is None or self.detail is not None:
                raise ValueError("Loaded verification manifest reads require a capture only")
        elif self.status is VerificationOutputManifestReadState.MISSING:
            if self.capture is not None or self.detail is not None:
                raise ValueError("Missing verification manifest reads cannot carry a payload")
        elif self.capture is not None or not self.detail:
            raise ValueError("Invalid or unavailable manifest reads require a detail only")

    def require_capture(self) -> VerificationOutputManifestCapture:
        """Return the loaded capture or reject use of a non-loaded read result."""
        if self.status is not VerificationOutputManifestReadState.LOADED or self.capture is None:
            raise ValueError("Verification manifest read did not load a capture")
        return self.capture


def _capture_stage_tree(
    directory: Path,
    stage: ArtifactStage,
    path_prefix: str | None = None,
) -> list[VerificationArtifact]:
    """Hash regular files under one registered stage directory without following links."""
    outputs: list[VerificationArtifact] = []
    root_prefix = stage if path_prefix is None else path_prefix

    def visit(current: Path, prefix: str) -> None:
        for child in sorted(current.iterdir(), key=lambda item: item.name):
            relative = f"{prefix}/{child.name}"
            mode = child.lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError(f"Verification output is a symlink: {relative}")
            if stat.S_ISDIR(mode):
                visit(child, relative)
            elif stat.S_ISREG(mode):
                outputs.append(
                    VerificationArtifact(stage=stage, path=relative, sha256=digest(child))
                )
            else:
                raise ValueError(f"Verification output is not a regular file: {relative}")

    visit(directory, root_prefix)
    return outputs


def _capture_artifacts(directory: Path) -> tuple[VerificationArtifact, ...]:
    report = repo_path(directory, "verification.json")
    if not stat.S_ISREG(report.lstat().st_mode):
        raise ValueError("Verification report must be a regular local file")
    outputs: list[VerificationArtifact] = []
    for path in sorted(directory.iterdir(), key=lambda item: item.name):
        mode = path.lstat().st_mode
        if path.name == "verification.json":
            continue
        if path.name == "verification-artifacts.json":
            if not stat.S_ISREG(mode):
                raise ValueError("Verification artifact manifest must be a regular local file")
            continue
        if path.name == "policy-deps":
            if not stat.S_ISDIR(mode):
                raise ValueError("Verification policy dependency environment must be a directory")
            wheelhouse = path / "wheelhouse"
            try:
                wheelhouse_state = wheelhouse.lstat()
            except FileNotFoundError:
                wheelhouse_state = None
            if wheelhouse_state is not None:
                if not stat.S_ISDIR(wheelhouse_state.st_mode):
                    raise ValueError("Native dependency wheelhouse must be a directory")
                runtime_path = directory / "runtime-environment.json"
                runtime_bytes, _ = read_regular_bytes(runtime_path, maximum=16 * 1024 * 1024)
                runtime_receipt = parse_model_text(
                    runtime_bytes.decode("utf-8"), NativeRuntimeEnvironmentReceipt
                )
                if runtime_receipt.dependency_replay is None:
                    raise ValueError(
                        "Retained native dependency wheels require replay metadata in the runtime receipt"
                    )
                verify_native_dependency_replay(path, runtime_receipt.dependency_replay)
                outputs.extend(
                    _capture_stage_tree(
                        wheelhouse,
                        "native-runtime",
                        path_prefix="policy-deps/wheelhouse",
                    )
                )
            else:
                runtime_path = directory / "runtime-environment.json"
                try:
                    runtime_bytes, _ = read_regular_bytes(runtime_path, maximum=16 * 1024 * 1024)
                except FileNotFoundError:
                    pass
                else:
                    runtime_receipt = parse_model_text(
                        runtime_bytes.decode("utf-8"), NativeRuntimeEnvironmentReceipt
                    )
                    if runtime_receipt.dependency_replay is not None:
                        raise ValueError(
                            "Runtime receipt names a missing native dependency wheelhouse"
                        )
            continue
        if stat.S_ISLNK(mode):
            raise ValueError(f"Verification output is a symlink: {path.name}")
        if stat.S_ISDIR(mode):
            if path.name not in {"native", "electrical"}:
                raise ValueError(
                    f"Verification output directory has no registered stage: {path.name}"
                )
            if path.name == "native":
                outputs.extend(_capture_stage_tree(path, "native"))
            else:
                outputs.extend(_capture_stage_tree(path, "electrical"))
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f"Verification output is not a regular file: {path.name}")
        stage = _stage_for_path(path.name)
        if stage is None:
            raise ValueError(f"Verification output has no registered stage: {path.name}")
        outputs.append(VerificationArtifact(stage=stage, path=path.name, sha256=digest(path)))
    outputs.sort(key=lambda artifact: artifact.path)
    if not {"verification.txt", "run.json", "events.log"} <= {
        artifact.path for artifact in outputs
    }:
        raise ValueError("Verification receipt is missing its journal outputs")
    if len(outputs) > 2000:
        raise ValueError("Verification output inventory exceeds the 2000-artifact limit")
    return tuple(outputs)


def save_verification_output_manifest(
    root: Path, directory: Path, start_hashes: SourceHashInventory
) -> VerificationOutputManifest:
    """Save evidence after journal closure, including failed verification runs."""
    report = repo_path(directory, "verification.json")
    artifacts = _capture_artifacts(directory)
    end_hashes = checkout_input_hashes(root)
    manifest = VerificationOutputManifest(
        schema_version="2",
        report_sha256=digest(report),
        source_stable=dict(start_hashes) == end_hashes,
        source_hashes=dict(start_hashes),
        artifacts=artifacts,
    )
    temporary = directory / "verification-artifacts.json.tmp"
    write_model(temporary, manifest)
    temporary.replace(directory / "verification-artifacts.json")
    return manifest


def inspect_verification_output_manifest(
    directory: Path, report_sha256: str
) -> VerificationOutputManifestRead:
    """Return a named read state for one report-bound v1 or v2 manifest."""
    try:
        path = repo_path(directory, "verification-artifacts.json")
    except ValueError as exc:
        return VerificationOutputManifestRead(
            status=VerificationOutputManifestReadState.INVALID,
            detail=str(exc) or "Invalid manifest path",
        )
    try:
        path.lstat()
    except FileNotFoundError:
        return VerificationOutputManifestRead(status=VerificationOutputManifestReadState.MISSING)
    except OSError as exc:
        return VerificationOutputManifestRead(
            status=VerificationOutputManifestReadState.UNAVAILABLE,
            detail=str(exc) or "Manifest path is unavailable",
        )

    try:
        content, _ = read_regular_bytes(path, maximum=16 * 1024 * 1024)
        document = content.decode("utf-8")
        header = parse_model_text(document, _VerificationOutputManifestHeader)
        manifest: ReadableVerificationOutputManifest
        if header.schema_version == "1":
            manifest = parse_model_text(document, LegacyVerificationOutputManifest)
        else:
            manifest = parse_model_text(document, VerificationOutputManifest)
    except FileNotFoundError:
        return VerificationOutputManifestRead(
            status=VerificationOutputManifestReadState.UNAVAILABLE,
            detail="Manifest disappeared while its bytes were being captured",
        )
    except OSError as exc:
        return VerificationOutputManifestRead(
            status=VerificationOutputManifestReadState.UNAVAILABLE,
            detail=str(exc) or "Manifest bytes are unavailable",
        )
    except (UnicodeError, ValueError) as exc:
        return VerificationOutputManifestRead(
            status=VerificationOutputManifestReadState.INVALID,
            detail=str(exc) or "Manifest bytes are invalid",
        )

    if manifest.report_sha256 != report_sha256:
        return VerificationOutputManifestRead(
            status=VerificationOutputManifestReadState.INVALID,
            detail="Verification artifact manifest does not bind the selected report",
        )
    capture = VerificationOutputManifestCapture(
        path=path,
        manifest=manifest,
        content=content,
        sha256=hashlib.sha256(content).hexdigest(),
    )
    return VerificationOutputManifestRead(
        status=VerificationOutputManifestReadState.LOADED,
        capture=capture,
    )


def capture_verification_output_manifest(
    directory: Path, report_sha256: str
) -> VerificationOutputManifestCapture | None:
    """Compatibility adapter preserving the nullable capture and error contract."""
    result = inspect_verification_output_manifest(directory, report_sha256)
    if result.status is VerificationOutputManifestReadState.LOADED:
        return result.require_capture()
    if result.status is VerificationOutputManifestReadState.MISSING:
        return None
    if result.status is VerificationOutputManifestReadState.INVALID:
        raise ValueError(result.detail)
    raise OSError(result.detail)


def read_verification_output_manifest_with_digest(
    directory: Path, report_sha256: str
) -> tuple[ReadableVerificationOutputManifest, str] | None:
    """Compatibility reader for callers that require the former positional pair."""
    capture = capture_verification_output_manifest(directory, report_sha256)
    return (capture.manifest, capture.sha256) if capture is not None else None


def read_verification_output_manifest(
    directory: Path, report_sha256: str
) -> ReadableVerificationOutputManifest | None:
    """Read a saved manifest when its checksum is not needed by the caller."""
    result = capture_verification_output_manifest(directory, report_sha256)
    return result.manifest if result is not None else None
