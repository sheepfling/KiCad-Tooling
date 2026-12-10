"""Load one source-bound channel from a retained measured-series receipt."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel

from .artifact_access import read_regular_bytes
from .contracts import parse_model_text
from .measured_series import MAX_SOURCE_BYTES, parse_measured_samples
from .measured_series_models import MeasuredSeriesReport
from .measured_series_receipts import measured_artifact_issues, read_measured_receipt
from .measured_source_freshness_models import (
    MeasuredSourceFreshnessReason,
    MeasuredSourceFreshnessRecord,
    MeasuredSourceFreshnessStatus,
)
from .model_primitives import Digest, RepositoryPath
from .project_source_access import project_owned_source_path

RequirementState = Literal["CURRENT", "MISSING", "INVALID", "NOT_SELECTED"]
Model = TypeVar("Model", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class ProjectModelCapture(Generic[Model]):
    """Retain one required model, its source bytes, and their exact identity."""

    path: Path
    content: bytes = field(repr=False)
    sha256: Digest
    model: Model

    def __post_init__(self) -> None:
        if hashlib.sha256(self.content).hexdigest() != self.sha256:
            raise ValueError("Project model bytes differ from their source digest")


@dataclass(frozen=True, slots=True)
class OptionalProjectModelRead(Generic[Model]):
    """Keep optional model state, captured bytes, and source identity together."""

    path: Path | None
    content: bytes | None = field(repr=False)
    sha256: Digest | None
    state: RequirementState
    model: Model | None
    issues: tuple[str, ...]

    def __post_init__(self) -> None:
        match self.state:
            case "NOT_SELECTED":
                valid = (
                    self.path is None
                    and self.content is None
                    and self.sha256 is None
                    and self.model is None
                    and bool(self.issues)
                )
            case "MISSING":
                valid = (
                    self.path is not None
                    and self.content is None
                    and self.sha256 is None
                    and self.model is None
                    and bool(self.issues)
                )
            case "INVALID":
                valid = (
                    self.path is not None
                    and self.content is not None
                    and self.sha256 is not None
                    and self.model is None
                    and bool(self.issues)
                )
            case "CURRENT":
                valid = (
                    self.path is not None
                    and self.content is not None
                    and self.sha256 is not None
                    and self.model is not None
                    and not self.issues
                )
            case _:
                valid = False
        if not valid:
            raise ValueError("Optional project model fields do not match its read state")
        if self.content is not None and hashlib.sha256(self.content).hexdigest() != self.sha256:
            raise ValueError("Optional project model bytes differ from their source digest")

    def invalidated(self, issue: str) -> OptionalProjectModelRead[Model]:
        """Retain the source while recording a consumer-level model rejection."""
        if self.state != "CURRENT" or not issue.strip():
            raise ValueError("Only a current optional model can be invalidated with an issue")
        return OptionalProjectModelRead(
            path=self.path,
            content=self.content,
            sha256=self.sha256,
            state="INVALID",
            model=None,
            issues=(*self.issues, issue),
        )


@dataclass(frozen=True, slots=True)
class MeasuredChannelEvidence:
    measured_path: Path
    measured_sha256: Digest
    measured: MeasuredSeriesReport
    source_freshness: MeasuredSourceFreshnessRecord
    source_sha256: Digest
    measured_unit: str | None
    artifact_issues: tuple[str, ...]
    times: tuple[Decimal, ...]
    values: tuple[Decimal, ...]
    issues: tuple[str, ...]

    @property
    def source_current(self) -> bool:
        """Keep existing review policies on the typed source observation."""
        return self.source_freshness.is_current


def read_project_model(
    root: Path, project_id: str, selected: Path, model: type[Model]
) -> ProjectModelCapture[Model]:
    """Read and hash one regular, non-executable JSON record in the project island."""
    path = project_owned_source_path(root, project_id, selected, ".json").absolute_path
    raw, _ = read_regular_bytes(path, maximum=1024 * 1024)
    return ProjectModelCapture(
        path=path,
        content=raw,
        sha256=hashlib.sha256(raw).hexdigest(),
        model=parse_model_text(raw.decode("utf-8"), model),
    )


def read_optional_project_model(
    root: Path, project_id: str, selected: Path | None, model: type[Model]
) -> OptionalProjectModelRead[Model]:
    """Read an optional authored requirement while preserving absent/invalid states."""
    if selected is None:
        return OptionalProjectModelRead(
            path=None,
            content=None,
            sha256=None,
            state="NOT_SELECTED",
            model=None,
            issues=("No requirement was selected.",),
        )
    path = project_owned_source_path(
        root, project_id, selected, ".json", require_existing=False
    ).absolute_path
    if not path.is_file():
        return OptionalProjectModelRead(
            path=path,
            content=None,
            sha256=None,
            state="MISSING",
            model=None,
            issues=("Selected requirement file is missing.",),
        )
    raw, _ = read_regular_bytes(path, maximum=1024 * 1024)
    checksum = hashlib.sha256(raw).hexdigest()
    try:
        requirement = parse_model_text(raw.decode("utf-8"), model)
    except (UnicodeDecodeError, ValueError) as exc:
        return OptionalProjectModelRead(
            path=path,
            content=raw,
            sha256=checksum,
            state="INVALID",
            model=None,
            issues=(f"Requirement is invalid: {exc}",),
        )
    return OptionalProjectModelRead(
        path=path,
        content=raw,
        sha256=checksum,
        state="CURRENT",
        model=requirement,
        issues=(),
    )


def inspect_measured_source_freshness(
    root: Path,
    project_id: str,
    source_csv: RepositoryPath,
    expected_sha256: Digest,
) -> MeasuredSourceFreshnessRecord:
    """Capture one safe project CSV and retain changed, missing, and unavailable states."""
    try:
        source = project_owned_source_path(
            root, project_id, Path(source_csv), ".csv", require_existing=False
        )
    except (OSError, ValueError):
        return MeasuredSourceFreshnessRecord(
            status=MeasuredSourceFreshnessStatus.UNAVAILABLE,
            reason=MeasuredSourceFreshnessReason.SOURCE_UNAVAILABLE,
            path=source_csv,
            expected_sha256=expected_sha256,
        )
    try:
        captured = read_regular_bytes(source.absolute_path, maximum=MAX_SOURCE_BYTES)
    except FileNotFoundError:
        return MeasuredSourceFreshnessRecord(
            status=MeasuredSourceFreshnessStatus.MISSING,
            reason=MeasuredSourceFreshnessReason.SOURCE_FILE_MISSING,
            path=source.repository_path,
            expected_sha256=expected_sha256,
        )
    except (OSError, ValueError):
        return MeasuredSourceFreshnessRecord(
            status=MeasuredSourceFreshnessStatus.UNAVAILABLE,
            reason=MeasuredSourceFreshnessReason.SOURCE_UNAVAILABLE,
            path=source.repository_path,
            expected_sha256=expected_sha256,
        )

    observed_sha256 = hashlib.sha256(captured.content).hexdigest()
    if observed_sha256 == expected_sha256:
        return MeasuredSourceFreshnessRecord(
            status=MeasuredSourceFreshnessStatus.CURRENT,
            path=source.repository_path,
            expected_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )
    return MeasuredSourceFreshnessRecord(
        status=MeasuredSourceFreshnessStatus.CHANGED,
        reason=MeasuredSourceFreshnessReason.SOURCE_BYTES_CHANGED,
        path=source.repository_path,
        expected_sha256=expected_sha256,
        observed_sha256=observed_sha256,
    )


def load_measured_channel(
    root: Path,
    project_id: str,
    measured_receipt: Path,
    source_csv: RepositoryPath,
    source_sha256: Digest,
    channel: str,
) -> MeasuredChannelEvidence:
    """Recheck retained measurement bytes, channel identity, and source freshness."""
    receipt = read_measured_receipt(root, project_id, measured_receipt)
    selected, measured, measured_sha = receipt.path, receipt.report, receipt.sha256
    issues: list[str] = []
    source_freshness = inspect_measured_source_freshness(
        root, project_id, source_csv, source_sha256
    )
    if source_freshness.message is not None:
        issues.append(source_freshness.message)
    if measured.source != source_csv or measured.source_sha256 != source_sha256:
        issues.append("Measured receipt source identity differs from the capture context.")
    artifact_issues = measured_artifact_issues(selected, measured)
    issues.extend(artifact_issues)
    if measured.status != "PASS":
        issues.append("Measured-series import did not pass; inspect its retained errors.")

    times: tuple[Decimal, ...] = ()
    values: tuple[Decimal, ...] = ()
    if measured.status == "PASS" and not artifact_issues:
        try:
            raw_saved, _ = read_regular_bytes(
                selected.parent / "source.csv", maximum=MAX_SOURCE_BYTES
            )
            all_times, groups = parse_measured_samples(
                raw_saved, measured.time_column, measured.time_unit, measured.channels
            )
            matches = [
                index for index, item in enumerate(measured.channels) if item.column == channel
            ]
            if not matches:
                issues.append("Capture channel is absent from the selected measured receipt.")
            else:
                times = all_times
                values = groups[matches[0]]
            if measured.samples != len(all_times):
                issues.append("Measured receipt sample count differs from retained source CSV.")
                artifact_issues = (*artifact_issues, "Retained sample count mismatch.")
        except (OSError, ValueError) as exc:
            issues.append(f"Retained measurement source could not be parsed: {exc}")
            artifact_issues = (*artifact_issues, "Retained source parse failed.")
    measured_unit = next((item.unit for item in measured.channels if item.column == channel), None)
    return MeasuredChannelEvidence(
        measured_path=selected,
        measured_sha256=measured_sha,
        measured=measured,
        source_freshness=source_freshness,
        source_sha256=source_sha256,
        measured_unit=measured_unit,
        artifact_issues=artifact_issues,
        times=times,
        values=values,
        issues=tuple(issues),
    )
