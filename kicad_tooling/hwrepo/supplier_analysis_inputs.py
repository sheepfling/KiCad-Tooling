"""Source-bound loading shared by supplier snapshot comparison views."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .artifact_access import artifact_path
from .parts_receipts import read_parts_receipt
from .project_source_hashes import capture_source_inventory_comparison
from .project_source_identity import current_project_source_identity
from .purchasing_models import PurchasingReport
from .report_receipt_access import read_report_receipt
from .source_state_models import (
    SourceHashComparisonMode,
    SourceInventoryFreshnessResult,
)
from .sourcing_models import SourcingSnapshot
from .supplier_analysis_models import SupplierSourceComparisonBasis


@dataclass(frozen=True, slots=True)
class SupplierSnapshotInput:
    path: Path
    snapshot: SourcingSnapshot
    sha256: str


@dataclass(frozen=True, slots=True)
class SupplierAnalysisInputs:
    parts_path: Path
    parts: PurchasingReport
    parts_sha256: str
    snapshots: tuple[SupplierSnapshotInput, ...]
    source_freshness: SourceInventoryFreshnessResult
    source_comparison_basis: SupplierSourceComparisonBasis


@dataclass(frozen=True, slots=True)
class SupplierInputsFreshnessEvidence:
    """Captured input selection that can revalidate supplier report publication."""

    root: Path
    project_id: str
    parts_receipt: Path
    snapshot_paths: tuple[Path, ...]
    captured_inputs: SupplierAnalysisInputs

    def verify(self) -> None:
        current = load_supplier_inputs(
            self.root,
            self.project_id,
            self.parts_receipt,
            self.snapshot_paths,
        )
        if current != self.captured_inputs:
            raise ValueError(
                "Parts source or selected supplier snapshots changed during receipt publication"
            )


def read_supplier_snapshot(root: Path, selected: Path) -> SupplierSnapshotInput:
    """Read one explicitly selected generated sourcing receipt inside build/."""
    try:
        relative = selected.relative_to(root) if selected.is_absolute() else selected
    except ValueError as exc:
        raise ValueError("Select a sourcing snapshot under this checkout's build/") from exc
    path = artifact_path(root, relative.as_posix())
    receipt = read_report_receipt(path, SourcingSnapshot)
    return SupplierSnapshotInput(path=receipt.path, snapshot=receipt.report, sha256=receipt.sha256)


def load_supplier_inputs(
    root: Path,
    project_id: str,
    parts_receipt: Path,
    snapshots: Sequence[Path],
) -> SupplierAnalysisInputs:
    """Load one source-bound parts receipt and distinct explicit snapshots."""
    if len(snapshots) < 2:
        raise ValueError("Select at least two sourcing snapshots")
    parts_receipt_capture = read_parts_receipt(root, parts_receipt, project_id)
    selected = tuple(read_supplier_snapshot(root, path) for path in snapshots)
    paths = {item.path for item in selected}
    ids = {item.snapshot.snapshot_id for item in selected}
    if len(paths) != len(selected) or len(ids) != len(selected):
        raise ValueError("Select different sourcing snapshot paths and IDs")
    current = current_project_source_identity(root, project_id)
    comparison = capture_source_inventory_comparison(
        root,
        current.source_hashes,
        {
            **parts_receipt_capture.report.source_hashes,
            **parts_receipt_capture.report.input_hashes,
        },
        mode=SourceHashComparisonMode.EXPECTED_PATHS,
    )
    source_comparison_basis = SupplierSourceComparisonBasis(
        current_project_manifest_sha256=current.project_manifest_sha256,
        current_project_source_hashes=current.source_hashes,
        comparison=comparison,
    )
    return SupplierAnalysisInputs(
        parts_path=parts_receipt_capture.path,
        parts=parts_receipt_capture.report,
        parts_sha256=parts_receipt_capture.sha256,
        snapshots=selected,
        source_freshness=comparison.freshness_result(),
        source_comparison_basis=source_comparison_basis,
    )
