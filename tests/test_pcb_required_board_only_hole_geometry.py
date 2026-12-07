"""Deterministic project-authored geometry checks for board-only NPTH references."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_component_inventory import (
    evaluate_native_component_inventory_coverage,
)
from kicad_tooling.hwrepo.pcb_connectivity_holes import PcbDrillHoleObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_required_board_only_hole_checks import (
    compare_required_board_only_hole_geometry,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_checks import (
    compare_required_board_only_references,
    required_board_only_reference_map_sha256,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from tests.design_lint_fixtures.pcb_component_inventory import (
    BOARD_SHA256,
    NETLIST_SHA256,
    PROBE_SHA256,
    SNAPSHOT_SHA256,
    coach,
    netlist,
    snapshot,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.required_board_only_reference"),
]

FOOTPRINT = "Synthetic:Mount_Hole"
CENTER = (40_000_000, 30_000_000)
DRILL_NM = 3_200_000


def hole(
    *,
    identity: str = "pad:11111111-1111-4111-8111-111111111111",
    center_nm: tuple[int, int] = CENTER,
    drill_nm: int = DRILL_NM,
    non_plated: bool = True,
) -> PcbDrillHoleObservation:
    return PcbDrillHoleObservation(
        id=identity,
        kind="pad",
        pad_uuid=identity.removeprefix("pad:"),
        footprint_reference="H1",
        footprint=FOOTPRINT,
        position_nm=center_nm,
        drill_size_nm=(drill_nm, drill_nm),
        shape="circle",
        non_plated=non_plated,
        surfaces=("front", "back"),
    )


def requirement(
    *,
    center_nm: tuple[int, int] = CENTER,
    position_tolerance_nm: int = 50_000,
    drill_nm: int = DRILL_NM,
    drill_tolerance_nm: int = 25_000,
    identity: str = "mount-1",
) -> PcbRequiredBoardOnlyReferenceMap:
    return PcbRequiredBoardOnlyReferenceMap(
        schema_version="2",
        basis="synthetic mechanical drawing with explicit board coordinates",
        requirements=(
            PcbRequiredBoardOnlyReference(
                reference="H1",
                footprint=FOOTPRINT,
                basis="required base-board NPTH",
                holes=(
                    PcbRequiredBoardOnlyHoleGeometry(
                        id=identity,
                        center_nm=center_nm,
                        position_tolerance_nm=position_tolerance_nm,
                        drill_diameter_nm=drill_nm,
                        drill_tolerance_nm=drill_tolerance_nm,
                    ),
                ),
            ),
        ),
    )


def hole_snapshot(
    *holes: PcbDrillHoleObservation,
    schema_version: str = "25",
) -> PcbConnectivitySnapshot:
    base = snapshot(
        "H1",
        schema_version="22",
        footprint_by_reference={"H1": FOOTPRINT},
    )
    payload = base.model_dump(mode="json")
    payload["schema_version"] = schema_version
    payload["board_thickness_nm"] = 1_600_000
    payload["drill_holes"] = [item.model_dump(mode="json") for item in holes]
    payload["via_pad_overlaps"] = []
    return PcbConnectivitySnapshot.model_validate_json(json.dumps(payload), strict=True)


def test_native_npth_matches_exact_geometry_and_inclusive_tolerances() -> None:
    specification = requirement()
    observed = hole_snapshot(hole(center_nm=(40_050_000, 29_950_000), drill_nm=3_225_000))

    assert (
        compare_required_board_only_references(
            specification,
            netlist(components={"U1": "Synthetic:Probe_Module"}),
            observed,
        )
        == ()
    )


def test_drill_mismatch_is_a_source_bound_review_candidate() -> None:
    specification = requirement()
    observed = hole_snapshot(hole(drill_nm=3_300_000))
    mismatches = compare_required_board_only_references(
        specification,
        netlist(components={"U1": "Synthetic:Probe_Module"}),
        observed,
    )

    assert mismatches[0].violations == ("required_hole_geometry_mismatch",)
    assert tuple(item.violation for item in mismatches[0].hole_mismatches) == ("geometry_mismatch",)
    coverage = evaluate_native_component_inventory_coverage(
        netlist(components={"U1": "Synthetic:Probe_Module"}),
        observed,
        mode="off",
        netlist_sha256=NETLIST_SHA256,
        board_path="synthetic/controller.kicad_pcb",
        board_sha256=BOARD_SHA256,
        snapshot_path="build/design-lint/native/snapshot.json",
        snapshot_sha256=SNAPSHOT_SHA256,
        probe_sha256=PROBE_SHA256,
        required_board_only_reference_map=specification,
        required_board_only_reference_mode="review",
    )
    report = evaluate(
        "synthetic-hole-geometry",
        coach(netlist(components={"U1": "Synthetic:Probe_Module"})),
        DesignLintPolicy(
            pcb_required_board_only_reference_map=specification,
            rules=(
                DesignLintRuleOverride(
                    rule_id="pcb.required_board_only_reference",
                    mode="review",
                    reason="synthetic fault/control test",
                ),
            ),
        ),
        pcb_component_inventory_coverage=coverage,
    )
    finding = next(
        item for item in report.findings if item.rule_id == "pcb.required_board_only_reference"
    )
    assert report.status == "REVIEW"
    assert finding.evidence["hole_mismatches"]


def test_plated_hole_does_not_satisfy_an_npth_requirement() -> None:
    mismatches = compare_required_board_only_hole_geometry(
        requirement().requirements[0],
        hole_snapshot(hole(non_plated=False)),
    )

    assert tuple(item.violation for item in mismatches) == ("missing",)


def test_multiple_native_candidates_are_reported_as_ambiguous() -> None:
    observed = hole_snapshot(
        hole(identity="pad:11111111-1111-4111-8111-111111111111"),
        hole(
            identity="pad:22222222-2222-4222-8222-222222222222",
            center_nm=(40_010_000, 30_000_000),
        ),
    )

    mismatches = compare_required_board_only_hole_geometry(requirement().requirements[0], observed)
    ambiguous = next(item for item in mismatches if item.violation == "ambiguous_match")
    assert ambiguous.native_hole_ids == (
        "pad:11111111-1111-4111-8111-111111111111",
        "pad:22222222-2222-4222-8222-222222222222",
    )


def test_unmapped_extra_npth_is_reported_when_expected_hole_matches() -> None:
    observed = hole_snapshot(
        hole(),
        hole(
            identity="pad:22222222-2222-4222-8222-222222222222",
            center_nm=(50_000_000, 30_000_000),
        ),
    )

    mismatches = compare_required_board_only_hole_geometry(requirement().requirements[0], observed)
    assert tuple(item.violation for item in mismatches) == ("unexpected",)
    assert mismatches[0].native_hole_ids == ("pad:22222222-2222-4222-8222-222222222222",)


def test_each_expected_hole_uses_one_native_hole_at_most_once() -> None:
    original = requirement()
    entry = original.requirements[0]
    second = PcbRequiredBoardOnlyHoleGeometry(
        id="mount-2",
        center_nm=(60_000_000, 30_000_000),
        drill_diameter_nm=DRILL_NM,
    )
    specification = PcbRequiredBoardOnlyReference(
        reference=entry.reference,
        footprint=entry.footprint,
        basis=entry.basis,
        holes=(entry.holes[0], second),
    )

    mismatches = compare_required_board_only_hole_geometry(
        specification,
        hole_snapshot(hole()),
    )

    assert tuple(item.violation for item in mismatches) == ("missing",)
    assert mismatches[0].requirement_id == "mount-2"


def test_geometry_contract_requires_schema_25_inventory() -> None:
    legacy_snapshot = hole_snapshot(hole(), schema_version="24")

    with pytest.raises(ValueError, match="schema 25"):
        compare_required_board_only_hole_geometry(requirement().requirements[0], legacy_snapshot)


def test_geometry_map_is_versioned_and_hole_order_does_not_change_its_digest() -> None:
    original = requirement()
    entry = original.requirements[0]
    second_hole = PcbRequiredBoardOnlyHoleGeometry(
        id="mount-2",
        center_nm=(60_000_000, 30_000_000),
        drill_diameter_nm=DRILL_NM,
    )
    first_holes = (entry.holes[0], second_hole)
    reversed_holes = tuple(reversed(first_holes))
    first = PcbRequiredBoardOnlyReferenceMap(
        schema_version="2",
        basis=original.basis,
        requirements=(entry.model_copy(update={"holes": first_holes}),),
    )
    second = PcbRequiredBoardOnlyReferenceMap(
        schema_version="2",
        basis=original.basis,
        requirements=(entry.model_copy(update={"holes": reversed_holes}),),
    )
    assert required_board_only_reference_map_sha256(
        first
    ) == required_board_only_reference_map_sha256(second)
    with pytest.raises(ValueError, match="schema version 2"):
        PcbRequiredBoardOnlyReferenceMap(
            basis=original.basis,
            requirements=(entry,),
        )
