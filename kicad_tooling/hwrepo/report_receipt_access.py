"""Select generated report paths and load reports with exact source identity."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import BaseModel

from .artifact_access import artifact_path, read_regular_bytes
from .contracts import parse_model_text
from .model_primitives import Digest

ReportT = TypeVar("ReportT", bound=BaseModel)


class ReportReceiptDirectoryStatus(StrEnum):
    """Describe how a saved output-directory value binds to its selected receipt."""

    MATCHED = "MATCHED"
    DIFFERENT = "DIFFERENT"
    INVALID = "INVALID"


@dataclass(frozen=True, slots=True)
class ReportReceiptDirectoryBinding:
    """Keep saved directory identity and its selected receipt path in one result."""

    status: ReportReceiptDirectoryStatus
    recorded_value: str
    selected_directory: Path
    resolved_directory: Path | None

    def __post_init__(self) -> None:
        if (self.status is ReportReceiptDirectoryStatus.INVALID) != (
            self.resolved_directory is None
        ):
            raise ValueError("Only invalid receipt directories may lack a resolved path")
        if self.status is ReportReceiptDirectoryStatus.MATCHED and (
            self.resolved_directory != self.selected_directory
        ):
            raise ValueError("A matched receipt directory must equal the selected directory")
        if self.status is ReportReceiptDirectoryStatus.DIFFERENT and (
            self.resolved_directory == self.selected_directory
        ):
            raise ValueError("A different receipt directory must differ from the selected path")

    @property
    def matches(self) -> bool:
        """Return whether the safely resolved saved directory is the selected path."""
        return self.status is ReportReceiptDirectoryStatus.MATCHED


@dataclass(frozen=True, slots=True)
class LoadedReportReceipt(Generic[ReportT]):
    """Validated report, selected path, and digest of the exact bytes parsed."""

    path: Path
    report: ReportT
    sha256: Digest


def selected_report_receipt_path(root: Path, requested: Path, filename: str) -> Path:
    """Keep a selected or absent receipt inside a configured generated build tree."""
    try:
        relative = requested.relative_to(root) if requested.is_absolute() else requested
    except ValueError as exc:
        raise ValueError("Select receipts inside this project checkout") from exc
    selected = artifact_path(root, relative.as_posix())
    if selected.name != filename and not selected.is_file() and selected.suffix != ".json":
        selected = artifact_path(root, (relative / filename).as_posix())
    return selected


def bind_report_receipt_directory(
    root: Path, recorded_value: str, selected_directory: Path
) -> ReportReceiptDirectoryBinding:
    """Resolve a saved directory through artifact policy and compare its identity."""
    path = Path(recorded_value)
    try:
        relative = path.relative_to(root) if path.is_absolute() else path
        resolved = artifact_path(root, relative.as_posix())
    except ValueError:
        return ReportReceiptDirectoryBinding(
            status=ReportReceiptDirectoryStatus.INVALID,
            recorded_value=recorded_value,
            selected_directory=selected_directory,
            resolved_directory=None,
        )
    return ReportReceiptDirectoryBinding(
        status=(
            ReportReceiptDirectoryStatus.MATCHED
            if resolved == selected_directory
            else ReportReceiptDirectoryStatus.DIFFERENT
        ),
        recorded_value=recorded_value,
        selected_directory=selected_directory,
        resolved_directory=resolved,
    )


def read_report_receipt(path: Path, model: type[ReportT]) -> LoadedReportReceipt[ReportT]:
    """Read one stable report file and bind its parsed model to those exact bytes."""
    captured = read_regular_bytes(path, maximum=16 * 1024 * 1024)
    return LoadedReportReceipt(
        path=path,
        report=parse_model_text(captured.content.decode("utf-8"), model),
        sha256=hashlib.sha256(captured.content).hexdigest(),
    )
