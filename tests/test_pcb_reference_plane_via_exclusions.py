"""Opt-in reference-plane handling for centered endpoint-via clearances."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy, PcbReferencePlaneMap, PcbViaObservation
from kicad_tooling.hwrepo.pcb_reference_planes import pcb_reference_plane_entries
from tests.design_lint_fixtures.pcb_reference_planes import (
    RULE,
    ZONE_GND,
    coach,
    mapping,
    report,
    requirement,
    snapshot,
    track,
    zone,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.pcb_reference_lint,
]

VIA_ID = "d" * 64
VIA_CENTER = (0, 5_000_000)
TRACK_END = (1_000_000, 5_000_000)


def _round_hole(center: tuple[int, int] = VIA_CENTER, radius_unit_nm: int = 1_000):
    offsets = (
        (300, 0),
        (277, 115),
        (212, 212),
        (115, 277),
        (0, 300),
        (-115, 277),
        (-212, 212),
        (-277, 115),
        (-300, 0),
        (-277, -115),
        (-212, -212),
        (-115, -277),
        (0, -300),
        (115, -277),
        (212, -212),
        (277, -115),
    )
    return tuple(
        (center[0] + x * radius_unit_nm, center[1] + y * radius_unit_nm) for x, y in offsets
    )


def _source(*holes: tuple[tuple[int, int], ...]):
    via = PcbViaObservation(
        id=VIA_ID,
        net="DATA",
        x_nm=VIA_CENTER[0],
        y_nm=VIA_CENTER[1],
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=400_000,
        drill_nm=200_000,
        kind="through",
        multiplicity=1,
    )
    return snapshot(
        track(start=VIA_CENTER, end=TRACK_END, start_vias=(VIA_ID,)),
        zones=(zone(ZONE_GND, holes=holes),),
        vias=(via,),
    )


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_authored_centered_round_endpoint_clearance_is_excluded() -> None:
    source = _source(_round_hole())
    baseline_map = mapping(requirement(minimum_fraction=0.9))
    baseline = pcb_reference_plane_entries(baseline_map, source)[0].tracks[0]
    assert (
        baseline.covered_fraction_numerator,
        baseline.covered_fraction_denominator,
    ) == (7, 10)
    assert baseline.below_minimum
    assert baseline.excluded_endpoint_via_clearance_via_ids == ()

    authored = requirement(
        minimum_fraction=0.9,
        exclude_centered_endpoint_via_clearances=True,
    )
    specification = mapping(authored)
    assert specification.schema_version == "2"
    entry = pcb_reference_plane_entries(specification, source)[0]
    measurement = entry.tracks[0]
    assert entry.exclude_centered_endpoint_via_clearances
    assert (
        measurement.covered_fraction_numerator,
        measurement.covered_fraction_denominator,
    ) == (1, 1)
    assert not measurement.below_minimum
    assert measurement.excluded_endpoint_via_clearance_via_ids == (VIA_ID,)

    lint = evaluate(
        "synthetic-plane",
        coach(),
        DesignLintPolicy(pcb_reference_plane_map=specification),
        pcb_reference_plane_coverage=report(specification, source),
    )
    assert lint.status == "PASS"
    assert not any(item.rule_id == RULE for item in lint.findings)


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_unrelated_plane_gap_stays_visible_after_opted_in_via_clearance_exclusion() -> None:
    circle = _round_hole()
    unrelated_gap = (
        (600_000, 4_900_000),
        (700_000, 4_900_000),
        (700_000, 5_100_000),
        (600_000, 5_100_000),
    )
    source = _source(circle, unrelated_gap)
    specification = mapping(
        requirement(
            minimum_fraction=0.9,
            exclude_centered_endpoint_via_clearances=True,
        )
    )
    entry = pcb_reference_plane_entries(specification, source)[0]
    measurement = entry.tracks[0]
    assert (
        measurement.covered_fraction_numerator,
        measurement.covered_fraction_denominator,
    ) == (6, 7)
    assert measurement.below_minimum
    assert measurement.excluded_endpoint_via_clearance_via_ids == (VIA_ID,)

    lint = evaluate(
        "synthetic-plane",
        coach(),
        DesignLintPolicy(pcb_reference_plane_map=specification),
        pcb_reference_plane_coverage=report(specification, source),
    )
    finding = next(item for item in lint.findings if item.rule_id == RULE)
    assert "project opted in to excluding centered endpoint-via clearances" in finding.message
    assert finding.evidence["excluded_endpoint_via_clearance_via_ids"] == (VIA_ID,)


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_ambiguous_centered_holes_remain_uncovered() -> None:
    circle = _round_hole()
    source = _source(circle).model_copy(
        update={
            "zones": (
                zone(ZONE_GND, holes=(circle,)),
                zone("00000000-0000-0000-0000-000000000003", holes=(circle,)),
            ),
        }
    )
    specification = mapping(
        requirement(
            minimum_fraction=0.9,
            exclude_centered_endpoint_via_clearances=True,
        )
    )

    measurement = pcb_reference_plane_entries(specification, source)[0].tracks[0]

    assert (
        measurement.covered_fraction_numerator,
        measurement.covered_fraction_denominator,
    ) == (7, 10)
    assert measurement.below_minimum
    assert measurement.excluded_endpoint_via_clearance_via_ids == ()


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_excluding_all_track_length_leaves_coverage_incomplete() -> None:
    source = _source(_round_hole(radius_unit_nm=4_000))
    specification = mapping(
        requirement(
            minimum_fraction=0.9,
            exclude_centered_endpoint_via_clearances=True,
        )
    )

    entry = pcb_reference_plane_entries(specification, source)[0]

    assert entry.status == "INCOMPLETE"
    assert any("no centerline left" in issue for issue in entry.issues)
    measurement = entry.tracks[0]
    assert (measurement.covered_fraction_numerator, measurement.covered_fraction_denominator) == (
        0,
        1,
    )
    assert measurement.excluded_endpoint_via_clearance_via_ids == (VIA_ID,)

    lint = evaluate(
        "synthetic-plane",
        coach(),
        DesignLintPolicy(pcb_reference_plane_map=specification),
        pcb_reference_plane_coverage=report(specification, source),
    )
    finding = next(item for item in lint.findings if item.rule_id == RULE)
    assert finding.evidence["coverage_status"] == ("INCOMPLETE",)
    assert finding.evidence["excluded_endpoint_via_clearance_via_ids"] == (VIA_ID,)


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_schema_one_and_square_or_offset_holes_do_not_enable_exclusion() -> None:
    authored = requirement(
        exclude_centered_endpoint_via_clearances=True,
    )
    with pytest.raises(ValidationError, match="require reference-plane map schema 2"):
        PcbReferencePlaneMap(
            basis="Synthetic version boundary",
            requirements=(authored,),
        )

    square = (
        (-300_000, 4_700_000),
        (300_000, 4_700_000),
        (300_000, 5_300_000),
        (-300_000, 5_300_000),
    )
    source = _source(square)
    specification = mapping(authored)
    measurement = pcb_reference_plane_entries(specification, source)[0].tracks[0]
    assert (
        measurement.covered_fraction_numerator,
        measurement.covered_fraction_denominator,
    ) == (7, 10)
    assert measurement.excluded_endpoint_via_clearance_via_ids == ()

    offset_round_hole = _round_hole(center=(100_000, VIA_CENTER[1]))
    offset_source = _source(offset_round_hole)
    offset_measurement = pcb_reference_plane_entries(specification, offset_source)[0].tracks[0]
    assert (
        offset_measurement.covered_fraction_numerator,
        offset_measurement.covered_fraction_denominator,
    ) == (3, 5)
    assert offset_measurement.below_minimum
    assert offset_measurement.endpoint_via_ids_with_center_in_reference_holes == (VIA_ID,)
    assert offset_measurement.excluded_endpoint_via_clearance_via_ids == ()
