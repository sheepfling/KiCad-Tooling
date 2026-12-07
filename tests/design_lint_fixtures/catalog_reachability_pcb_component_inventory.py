"""Synthetic PCB component-inventory coverage for catalog reachability."""

from __future__ import annotations

from kicad_tooling.hwrepo.pcb_board_only_footprint_models import (
    PcbBoardOnlyFootprint,
    PcbBoardOnlyFootprintCoverage,
)
from kicad_tooling.hwrepo.pcb_component_inventory_models import (
    PcbComponentInventoryCoverageReport,
    PcbComponentValueMismatch,
    PcbMissingFootprintPlacement,
    PcbPopulationMismatch,
)
from kicad_tooling.hwrepo.pcb_pad_net_models import PcbSchematicBoardPadNetMismatch
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyReferenceCoverage,
    PcbRequiredBoardOnlyReferenceMismatch,
)
from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
    PcbRequiredFittedReferenceCoverage,
    PcbRequiredFittedReferenceMismatch,
)


def pcb_component_inventory_coverage(
    netlist_sha256: str,
) -> PcbComponentInventoryCoverageReport:
    """Return one synthetic coverage record that emits inventory review rules."""
    return PcbComponentInventoryCoverageReport(
        status="COMPLETE",
        mode="review",
        netlist_sha256=netlist_sha256,
        board_path="projects/synthetic/kicad/controller.kicad_pcb",
        board_sha256="b" * 64,
        snapshot_path="build/design-lint/synthetic-pcb-inventory/snapshot.json",
        snapshot_sha256="c" * 64,
        snapshot_schema="13",
        kicad_version="10.0.5",
        image="registry.example/kicad:10.0.5@sha256:" + "d" * 64,
        probe_sha256="e" * 64,
        missing_placements=(
            PcbMissingFootprintPlacement(
                reference="U2",
                assigned_footprint="Package_SO:SOIC-8",
            ),
        ),
        population_mismatches=(
            PcbPopulationMismatch(reference="U1", schematic_dnp=False, board_dnp=True),
        ),
        value_comparison_status="COMPLETE",
        value_mismatches=(
            PcbComponentValueMismatch(
                reference="U3",
                schematic_value="Synthetic schematic value",
                board_value="Synthetic board value",
            ),
        ),
        pad_net_comparison_status="COMPLETE",
        pad_net_mismatches=(
            PcbSchematicBoardPadNetMismatch(
                reference="U4",
                pin="1",
                mismatch="net_assignment_differs",
                schematic_net="SYNTHETIC_SIGNAL",
                board_net="SYNTHETIC_OTHER",
            ),
        ),
        board_only_footprint_coverage=PcbBoardOnlyFootprintCoverage(
            status="COMPLETE",
            mode="review",
            footprints=(
                PcbBoardOnlyFootprint(
                    reference="J6",
                    footprint="Synthetic:Board_Only_Connector",
                ),
            ),
        ),
        required_fitted_reference_coverage=PcbRequiredFittedReferenceCoverage(
            status="COMPLETE",
            mode="block",
            map_sha256="f" * 64,
            requirement_count=1,
            mismatches=(
                PcbRequiredFittedReferenceMismatch(
                    reference="U5",
                    basis="synthetic assembly requirement",
                    expected_footprint="Package_QFP:TQFP-48",
                    schematic_footprint="Package_QFP:TQFP-48",
                    board_footprint="Package_QFP:TQFP-48",
                    schematic_dnp=True,
                    board_dnp=True,
                    violations=("schematic_component_dnp", "board_footprint_dnp"),
                ),
            ),
        ),
        required_board_only_reference_coverage=PcbRequiredBoardOnlyReferenceCoverage(
            status="COMPLETE",
            mode="block",
            map_sha256="a" * 64,
            requirement_count=1,
            mismatches=(
                PcbRequiredBoardOnlyReferenceMismatch(
                    reference="H1",
                    basis="synthetic mechanical reference requirement",
                    expected_footprint="MountingHole:NPTH_3.2mm",
                    board_footprint=None,
                    violations=("board_reference_missing",),
                ),
            ),
        ),
    )
