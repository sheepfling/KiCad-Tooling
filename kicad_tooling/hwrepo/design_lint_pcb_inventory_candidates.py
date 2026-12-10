"""Route PCB inventory coverage to its source-bound candidate owners."""

from __future__ import annotations

from .design_lint_pcb_board_only_candidates import pcb_board_only_footprint_candidates
from .design_lint_pcb_component_inventory_candidates import pcb_component_inventory_candidates
from .design_lint_pcb_pad_net_candidates import pcb_pad_net_candidates
from .design_lint_pcb_required_fitted_reference_candidates import (
    pcb_required_fitted_reference_candidates,
)
from .design_lint_types import Candidate
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport


def scan_pcb_inventory_candidates(
    report: PcbComponentInventoryCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Dispatch one inventory report to all PCB reference and assignment checks."""
    return (
        *pcb_component_inventory_candidates(report),
        *pcb_board_only_footprint_candidates(report),
        *pcb_required_fitted_reference_candidates(report),
        *pcb_pad_net_candidates(report),
    )
