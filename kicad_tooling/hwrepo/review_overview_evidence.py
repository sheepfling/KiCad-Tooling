"""Safe generated-receipt reads and hash comparisons for project overviews."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel

from .artifact_access import capture_artifact_digest
from .catalog_source_models import CatalogSourceIdentity
from .contracts import repo_path
from .project_models import ProjectConfig
from .project_source_hashes import compare_source_inventory_freshness
from .report_receipt_access import (
    bind_report_receipt_directory,
    read_report_receipt,
)
from .report_receipt_access import (
    selected_report_receipt_path as selected_receipt,
)
from .review_overview_models import OverviewLink
from .source_state_models import SourceHashComparisonMode, SourceHashInventory

Model = TypeVar("Model", bound=BaseModel)


class ArtifactDigestEntry(Protocol):
    path: str
    sha256: str


@dataclass(frozen=True, slots=True)
class ReviewContext:
    root: Path
    project_id: str
    config: ProjectConfig
    source_hashes: SourceHashInventory
    toolchains_catalog_source: CatalogSourceIdentity | None = None


def read_receipt(path: Path, model: type[Model]) -> tuple[Model, str]:
    """Compatibility adapter for callers that require the former positional pair."""
    receipt = read_report_receipt(path, model)
    return receipt.report, receipt.sha256


def recorded_directory(root: Path, value: str, expected: Path) -> bool:
    """Compatibility adapter for the shared typed report-directory binding."""
    return bind_report_receipt_directory(root, value, expected).matches


def source_mismatch(
    context: ReviewContext, expected: SourceHashInventory, *, exact_scope: bool
) -> str | None:
    """Compatibility adapter for the former overview-owned freshness helper."""
    result = compare_source_inventory_freshness(
        context.root,
        context.source_hashes,
        expected,
        mode=(
            SourceHashComparisonMode.EXACT_INVENTORY
            if exact_scope
            else SourceHashComparisonMode.EXPECTED_PATHS
        ),
    )
    return result.message


def checked_artifact_digest(root: Path, path: Path) -> str | None:
    """Compatibility adapter for the shared typed artifact digest capture."""
    try:
        return capture_artifact_digest(root, path).sha256
    except (OSError, ValueError):
        return None


def checked_link(
    context: ReviewContext,
    path: Path,
    label: str,
    expected: str | None = None,
) -> OverviewLink | None:
    """Link only stable local files, matching the receipt hash when one exists."""
    try:
        actual = capture_artifact_digest(context.root, path).sha256
    except (OSError, ValueError):
        return None
    if expected is not None and actual != expected:
        return None
    try:
        return OverviewLink(
            label=label,
            path=path.relative_to(context.root).as_posix(),
            sha256=actual,
            receipt_bound=expected is not None,
        )
    except ValueError:
        return None


def artifact_issues(
    context: ReviewContext,
    directory: Path,
    recorded: Mapping[str, str] | Sequence[ArtifactDigestEntry],
) -> tuple[str, ...]:
    """Verify every file named by a saved receipt, including non-displayed outputs."""
    issues: list[str] = []
    if len(recorded) > 2000:
        return ("Receipt lists more than 2000 artifacts; inventory was not verified.",)
    entries = (
        tuple(sorted(recorded.items()))
        if isinstance(recorded, Mapping)
        else tuple(sorted((artifact.path, artifact.sha256) for artifact in recorded))
    )
    for name, expected in entries:
        try:
            path = repo_path(directory, name)
            link = checked_link(context, path, name, expected)
        except ValueError:
            link = None
        if link is None:
            issues.append(f"Recorded artifact changed or is missing: {name}")
    return tuple(issues)


def dependency_issue(context: ReviewContext, value: str, expected: str) -> str | None:
    """Verify one referenced source receipt without scanning for replacement runs."""
    try:
        selected = selected_receipt(context.root, Path(value), Path(value).name)
        if checked_link(context, selected, selected.name, expected) is None:
            return f"Referenced receipt changed or is missing: {value}"
    except ValueError:
        return f"Referenced receipt is outside the selected checkout: {value}"
    return None
