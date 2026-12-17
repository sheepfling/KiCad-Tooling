"""Deterministic native-snapshot checks for authored thermal-via coverage."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_pcb_thermal_via_candidate_evidence import (
    PcbThermalViaCandidate,
    pcb_thermal_via_coverage_candidates,
)
from kicad_tooling.hwrepo.design_lint_pcb_thermal_via_policy import (
    normalize_thermal_via_coverage,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from kicad_tooling.hwrepo.pcb_thermal_via_models import (
    PcbThermalViaMap,
)
from tests.pcb_thermal_via_support import (
    BOARD_SHA256,
    NETLIST_SHA256,
    netlist,
    requirement,
    snapshot,
    source_evidence,
    thermal_map,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def _coverage(authored: PcbThermalViaMap, observed=None):
    return pcb_thermal_via_coverage(
        authored,
        evidence=source_evidence(observed),
        netlist_sha256=NETLIST_SHA256,
        netlist=netlist(),
        mode="review",
    )


def test_missing_connected_via_emits_source_bound_finding() -> None:
    authored = thermal_map(requirement(minimum=2))
    report = _coverage(
        authored,
        snapshot(
            connected_offsets_nm=((500_000, 0),),
            unconnected_offsets_nm=((-500_000, 0),),
        ),
    )

    (entry,) = report.entries
    (candidate,) = pcb_thermal_via_coverage_candidates(report)

    assert report.status == "INCOMPLETE"
    assert report.board_sha256 == BOARD_SHA256
    assert report.netlist_sha256 == NETLIST_SHA256
    assert entry.connected_via_count == 1
    assert len(entry.vias) == 1
    assert entry.vias[0].counted
    assert isinstance(candidate, PcbThermalViaCandidate)
    assert candidate.rule_id == "pcb.thermal_via_coverage"
    assert candidate.source_evidence.report == report
    assert candidate.evidence["minimum_connected_through_vias"] == ("2",)
    assert candidate.evidence["connected_via_count"] == ("1",)
    assert candidate.evidence["board_sha256"] == (BOARD_SHA256,)


def test_exact_radius_boundary_and_authored_minimum_are_a_valid_control() -> None:
    authored = thermal_map(requirement(minimum=2, radius_um=1_000))
    report = _coverage(
        authored,
        snapshot(connected_offsets_nm=((1_000_000, 0), (-1_000_000, 0))),
    )

    (entry,) = report.entries

    assert report.status == "COMPLETE"
    assert entry.status == "COMPLETE"
    assert entry.connected_via_count == 2
    assert all(item.disposition == "COUNTED" for item in entry.vias)
    assert pcb_thermal_via_coverage_candidates(report) == ()


def test_nearby_vias_outside_the_authored_radius_are_not_counted() -> None:
    authored = thermal_map(requirement(minimum=1, radius_um=1_000))
    report = _coverage(authored, snapshot(connected_offsets_nm=((1_000_001, 0),)))

    (entry,) = report.entries

    assert report.status == "INCOMPLETE"
    assert entry.connected_via_count == 0
    assert entry.vias[0].disposition == "OUTSIDE_RADIUS"
    assert pcb_thermal_via_coverage_candidates(report)


def test_coincident_native_vias_do_not_inflate_thermal_via_count() -> None:
    observed = snapshot(connected_offsets_nm=((500000, 0),))
    via = observed.vias[0].model_copy(update={"multiplicity": 2})
    observed = observed.model_copy(update={"vias": (via,)})
    report = _coverage(thermal_map(requirement(minimum=2)), observed)
    assert report.entries[0].connected_via_count == 1
    assert report.status == "INCOMPLETE"


def test_thermal_via_spacing_uses_inclusive_center_distance() -> None:
    req = requirement(minimum=2).model_copy(update={"minimum_via_spacing_um": 1000})
    observed = snapshot(connected_offsets_nm=((500000, 0), (-500000, 0)))
    assert _coverage(thermal_map(req), observed).status == "COMPLETE"
    tighter = req.model_copy(update={"minimum_via_spacing_um": 1001})
    failed = _coverage(thermal_map(tighter), observed)
    assert failed.status == "INCOMPLETE"
    assert any("spacing limit" in issue for issue in failed.entries[0].issues)


def test_default_thermal_map_digest_preserves_legacy_encoding() -> None:
    import hashlib

    from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import map_sha256

    authored = thermal_map()
    legacy = authored.model_dump_json(
        exclude={
            "requirements": {
                0: {
                    "minimum_via_spacing_um",
                    "minimum_radius_um",
                    "minimum_via_diameter_um",
                    "minimum_via_drill_um",
                    "via_aspect_limit",
                    "minimum_via_annular_ring_um",
                    "minimum_via_spread_um2",
                    "maximum_via_link_um",
                    "inner_via_radius_um",
                    "minimum_inner_vias",
                    "maximum_nearest_via_distance_um",
                    "maximum_via_centroid_offset_um",
                    "required_direct_plane_layers",
                    "shared_plane_pads",
                    "minimum_direct_plane_area_um2",
                    "minimum_occupied_quadrants",
                    "require_common_plane_island",
                }
            }
        }
    )
    assert map_sha256(authored) == hashlib.sha256(legacy.encode()).hexdigest()


def test_thermal_via_annulus_includes_both_boundaries() -> None:
    req = requirement(minimum=2, radius_um=1000).model_copy(update={"minimum_radius_um": 500})
    observed = snapshot(
        connected_offsets_nm=((500000, 0), (-1000000, 0), (499999, 0), (1000001, 0))
    )
    report = _coverage(thermal_map(req), observed)
    assert report.status == "COMPLETE"
    assert report.entries[0].connected_via_count == 2
    assert {via.disposition for via in report.entries[0].vias} == {
        "COUNTED",
        "INSIDE_MINIMUM_RADIUS",
        "OUTSIDE_RADIUS",
    }
    with pytest.raises(ValidationError, match="minimum radius"):
        type(req).model_validate({**req.model_dump(), "minimum_radius_um": 1001})


def test_retained_thermal_vias_must_match_their_center_geometry() -> None:
    report = _coverage(thermal_map(), snapshot())
    entry = report.entries[0]
    data = entry.model_dump()
    via = data["vias"][0]
    for changes in ({"distance_nm": 1}, {"net": "OTHER"}, {"kind": "micro"}):
        with pytest.raises(ValidationError):
            type(entry).model_validate({**data, "vias": ({**via, **changes}, *data["vias"][1:])})
    with pytest.raises(ValidationError, match="unique identities"):
        type(entry).model_validate({**data, "vias": (*data["vias"], via)})


@pytest.mark.parametrize(
    ("via_kind", "start_layer", "end_layer", "expected_disposition"),
    (
        ("blind", "F.Cu", "B.Cu", "NOT_THROUGH"),
        ("through", "F.Cu", "In1.Cu", "WRONG_LAYER_SPAN"),
    ),
    ids=("blind-via", "partial-layer-span"),
)
def test_non_through_or_partial_stack_vias_do_not_meet_requirement(
    via_kind: str,
    start_layer: str,
    end_layer: str,
    expected_disposition: str,
) -> None:
    authored = thermal_map(requirement(minimum=1))
    report = _coverage(
        authored,
        snapshot(
            connected_offsets_nm=((0, 0),),
            via_kind=via_kind,
            start_layer=start_layer,
            end_layer=end_layer,
        ),
    )

    (entry,) = report.entries

    assert report.status == "INCOMPLETE"
    assert entry.connected_via_count == 0
    assert entry.vias[0].disposition == expected_disposition


def test_stack_footprint_net_and_fitted_identity_mismatches_are_incomplete() -> None:
    authored = thermal_map(requirement(minimum=1))
    cases = (
        snapshot(connected_offsets_nm=((0, 0),), copper_stack=("F.Cu", "In1.Cu", "B.Cu")),
        snapshot(connected_offsets_nm=((0, 0),), footprint="Synthetic:Other"),
        snapshot(connected_offsets_nm=((0, 0),), pad_net="OTHER"),
        snapshot(connected_offsets_nm=((0, 0),), dnp=True),
    )

    for observed in cases:
        report = _coverage(authored, observed)
        (entry,) = report.entries
        assert entry.status == "INCOMPLETE"
        assert entry.issues
        assert pcb_thermal_via_coverage_candidates(report)


def test_schematic_net_divergence_is_not_hidden_by_matching_board_metadata() -> None:
    authored = thermal_map(requirement(minimum=1))
    report = pcb_thermal_via_coverage(
        authored,
        evidence=source_evidence(snapshot(connected_offsets_nm=((0, 0),))),
        netlist_sha256=NETLIST_SHA256,
        netlist=netlist(pad_net="OTHER"),
        mode="review",
    )

    (entry,) = report.entries

    assert entry.observed_net == entry.expected_net == "PGND"
    assert entry.schematic_net == "OTHER"
    assert entry.status == "INCOMPLETE"
    assert any("Schematic net" in issue for issue in entry.issues)


def test_unsupported_source_and_disabled_modes_are_explicit() -> None:
    authored = thermal_map()
    blocked = pcb_thermal_via_coverage(
        authored,
        evidence=None,
        netlist_sha256=None,
        netlist=None,
        mode="block",
    )
    disabled = pcb_thermal_via_coverage(
        authored,
        evidence=None,
        netlist_sha256=None,
        netlist=None,
        mode="off",
    )

    assert blocked.status == "BLOCKED"
    assert pcb_thermal_via_coverage_candidates(blocked)[0].evidence["issue"]
    assert disabled.status == "DISABLED"
    assert pcb_thermal_via_coverage_candidates(disabled) == ()


def test_policy_normalization_rebinds_map_and_board_identity_and_preserves_mode() -> None:
    authored = thermal_map()
    report = _coverage(authored)
    policy = DesignLintPolicy(
        pcb_thermal_via_map=authored,
        rules=(
            {
                "rule_id": "pcb.thermal_via_coverage",
                "mode": "block",
                "reason": "Synthetic policy test",
            },
        ),
    )

    normalized = normalize_thermal_via_coverage(
        policy,
        source_hashes={"projects/synthetic/board.kicad_pcb": BOARD_SHA256},
        coverage=report,
    )
    stale_board = normalize_thermal_via_coverage(
        policy,
        source_hashes={"projects/synthetic/board.kicad_pcb": "a" * 64},
        coverage=report,
    )

    assert normalized.status == "COMPLETE"
    assert normalized.mode == "block"
    assert stale_board.status == "BLOCKED"
    assert "current PCB source" in (stale_board.issue or "")


def test_map_requires_unique_exact_pads_and_consistent_component_references() -> None:
    with pytest.raises(ValidationError, match="belong"):
        requirement(pad="U2.1")
    with pytest.raises(ValidationError, match="repeat a layer"):
        requirement(copper_stack=("F.Cu", "F.Cu"))
    with pytest.raises(ValidationError, match="only one thermal-via requirement"):
        PcbThermalViaMap(
            basis="Synthetic duplicate mapped pad test",
            requirements=(
                requirement(requirement_id="first"),
                requirement(requirement_id="second"),
            ),
        )


def test_requirement_threshold_changes_only_the_authored_result() -> None:
    observed = snapshot(connected_offsets_nm=((0, 0),))
    one_via = _coverage(thermal_map(requirement(minimum=1)), observed)
    two_vias = _coverage(thermal_map(requirement(minimum=2)), observed)

    assert one_via.entries[0].connected_via_count == two_vias.entries[0].connected_via_count == 1
    assert one_via.entries[0].status == "COMPLETE"
    assert two_vias.entries[0].status == "INCOMPLETE"


def test_requirement_and_via_order_are_canonical() -> None:
    first = requirement(requirement_id="z-last", pad="U1.1")
    second = requirement(requirement_id="a-first", reference="U2", pad="U2.1")
    authored = thermal_map(first, second)
    report = _coverage(authored)

    assert tuple(item.id for item in report.entries) == ("a-first", "z-last")
    assert tuple(item.id for item in report.entries[1].vias) == tuple(
        sorted(item.id for item in report.entries[1].vias)
    )


@pytest.mark.parametrize(
    ("field", "limit", "failure"),
    (
        ("minimum_via_diameter_um", 600, "VIA_DIAMETER_BELOW_MINIMUM"),
        ("minimum_via_drill_um", 300, "VIA_DRILL_BELOW_MINIMUM"),
        ("minimum_via_annular_ring_um", 150, "VIA_ANNULAR_RING_BELOW_MINIMUM"),
    ),
)
def test_thermal_via_dimensions_use_inclusive_authored_limits(field, limit, failure) -> None:
    req = requirement(minimum=2)
    control = type(req).model_validate({**req.model_dump(), field: limit})
    fault = type(req).model_validate({**req.model_dump(), field: limit + 1})
    observed = snapshot()
    assert _coverage(thermal_map(control), observed).status == "COMPLETE"
    report = _coverage(thermal_map(fault), observed)
    assert report.status == "INCOMPLETE"
    assert all(via.disposition == failure for via in report.entries[0].vias)
    (candidate,) = pcb_thermal_via_coverage_candidates(report)
    assert candidate.evidence[field] == (str(limit + 1),)


def test_retained_counted_via_dimensions_cannot_violate_authored_limits() -> None:
    req = requirement().model_copy(update={"minimum_via_annular_ring_um": 150})
    entry = _coverage(thermal_map(req), snapshot()).entries[0]
    data = entry.model_dump()
    for changes in ({"diameter_nm": 599999}, {"drill_nm": 300001}, {"drill_nm": None}):
        with pytest.raises(ValidationError):
            type(entry).model_validate(
                {**data, "vias": ({**data["vias"][0], **changes}, *data["vias"][1:])}
            )


def test_thermal_via_spread_rejects_collinear_centers_and_checks_exact_area() -> None:
    req = requirement(minimum=3, radius_um=2000).model_copy(
        update={"minimum_via_spread_um2": 500000}
    )
    triangle = snapshot(connected_offsets_nm=((0, 0), (1000000, 0), (0, 1000000)))
    report = _coverage(thermal_map(req), triangle)
    entry = report.entries[0]
    assert report.status == "COMPLETE"
    assert entry.via_spread_area_twice_nm2 == 1_000_000_000_000
    tighter = req.model_copy(update={"minimum_via_spread_um2": 500001})
    assert _coverage(thermal_map(tighter), triangle).status == "INCOMPLETE"
    line = snapshot(connected_offsets_nm=((0, 0), (500000, 0), (1000000, 0)))
    failed = _coverage(thermal_map(req), line)
    assert failed.status == "INCOMPLETE"
    assert failed.entries[0].via_spread_area_twice_nm2 == 0
    (candidate,) = pcb_thermal_via_coverage_candidates(failed)
    assert candidate.evidence["minimum_via_spread_um2"] == ("500000",)
    with pytest.raises(ValidationError, match="spread area"):
        type(entry).model_validate({**entry.model_dump(), "via_spread_area_twice_nm2": 1})


def test_thermal_via_centroid_offset_is_inclusive_and_uses_distinct_centers() -> None:
    req = requirement(minimum=2).model_copy(update={"maximum_via_centroid_offset_um": 500})
    observed = snapshot(connected_offsets_nm=((0, 0), (1000000, 0), (1000000, 0)))
    control = _coverage(thermal_map(req), observed)
    assert control.status == "COMPLETE"
    assert control.entries[0].via_centroid_offset_squared == (1000000000000, 4)
    fault = req.model_copy(update={"maximum_via_centroid_offset_um": 499})
    failed = _coverage(thermal_map(fault), observed)
    assert failed.status == "INCOMPLETE"
    (candidate,) = pcb_thermal_via_coverage_candidates(failed)
    assert candidate.evidence["maximum_via_centroid_offset_um"] == ("499",)
    entry = control.entries[0]
    with pytest.raises(ValidationError, match="centroid offset"):
        type(entry).model_validate({**entry.model_dump(), "via_centroid_offset_squared": (1, 1)})


def test_thermal_via_centroid_cannot_pass_without_counted_centers() -> None:
    req = requirement(minimum=1).model_copy(update={"maximum_via_centroid_offset_um": 500})
    report = _coverage(thermal_map(req), snapshot(connected_offsets_nm=()))
    assert report.status == "INCOMPLETE"
    assert report.entries[0].via_centroid_offset_squared is None


def test_thermal_via_report_cannot_hide_or_duplicate_incomplete_entries() -> None:
    report = _coverage(thermal_map(requirement(minimum=3)), snapshot())
    payload = report.model_dump()
    for changes in (
        {"status": "COMPLETE"},
        {"entries": ()},
        {"entries": (*payload["entries"], *payload["entries"])},
    ):
        with pytest.raises(ValidationError, match="thermal-via|Thermal-via"):
            type(report).model_validate({**payload, **changes})


def test_thermal_via_normalization_rejects_missing_or_changed_authored_rows() -> None:
    first = requirement(requirement_id="first")
    second = requirement(requirement_id="second", reference="U2", pad="U2.1")
    authored = thermal_map(first, second)
    report = _coverage(authored)
    policy = DesignLintPolicy(pcb_thermal_via_map=authored)
    hashes = {"projects/synthetic/board.kicad_pcb": BOARD_SHA256}
    assert normalize_thermal_via_coverage(policy, source_hashes=hashes, coverage=report) == report
    first_entry = next(item for item in report.entries if item.id == "first")
    for entries in (
        (first_entry,),
        (first_entry.model_copy(update={"minimum_via_diameter_um": 600}), report.entries[1]),
    ):
        altered = report.model_copy(update={"entries": entries})
        normalized = normalize_thermal_via_coverage(policy, source_hashes=hashes, coverage=altered)
        assert normalized.status == "BLOCKED"
        assert "authored requirements" in (normalized.issue or "")
