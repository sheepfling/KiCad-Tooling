"""Project-mapped reference-net transition heuristic regressions."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbTrackObservation,
    PcbZoneObservation,
)
from kicad_tooling.hwrepo.pcb_reference_plane_models import (
    PcbReferencePlaneCoverageEntry,
    PcbReferencePlaneNetCoverage,
    PcbReferencePlaneTransitionTrack,
)
from kicad_tooling.hwrepo.pcb_reference_plane_transitions import (
    pcb_reference_plane_transition_cases,
)
from tests.design_lint_fixtures.pcb_reference_planes import (
    ZONE_GND,
    ZONE_OTHER,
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
]


RULE = "pcb.reference_plane_net_transition"
BASE_RULE = "pcb.reference_plane_coverage"
LEFT_HALF = ((0, 0), (5_000_000, 0), (5_000_000, 10_000_000), (0, 10_000_000))
RIGHT_HALF = (
    (5_000_000, 0),
    (10_000_000, 0),
    (10_000_000, 10_000_000),
    (5_000_000, 10_000_000),
)


def _evaluate(
    *,
    tracks: tuple[PcbTrackObservation, ...],
    zones: tuple[PcbZoneObservation, ...],
    minimum_um: int = 2,
    minimum_fraction: float = 0.0,
):
    specification = mapping(
        requirement(
            minimum_fraction=minimum_fraction,
            transition_minimum_aggregate_coverage_um=minimum_um,
        )
    )
    return evaluate(
        "synthetic-reference-transition",
        coach("synthetic-reference-transition"),
        DesignLintPolicy(pcb_reference_plane_map=specification),
        pcb_reference_plane_coverage=report(specification, snapshot(*tracks, zones=zones)),
    )


def _transition_entry(
    *tracks: PcbReferencePlaneTransitionTrack,
) -> PcbReferencePlaneCoverageEntry:
    return PcbReferencePlaneCoverageEntry(
        id="data-reference",
        status="INCOMPLETE",
        basis="Synthetic route-component contract",
        signal_net="DATA",
        signal_layers=("F.Cu",),
        reference_net="GND",
        minimum_track_length_um=1,
        minimum_referenced_fraction=0.0,
        transition_minimum_aggregate_coverage_um=2,
        tracks=(),
        transition_tracks=tracks,
        issues=("Synthetic entry isolates transition grouping",),
    )


def _mixed_net_track(
    identity: str, *, contacts: tuple[str, ...] = ()
) -> PcbReferencePlaneTransitionTrack:
    return PcbReferencePlaneTransitionTrack(
        track_uuid=identity,
        signal_layer="F.Cu",
        reference_layer="In1.Cu",
        segment_length_nm=5_000_000,
        connected_track_uuids=contacts,
        net_coverages=(
            PcbReferencePlaneNetCoverage(
                net="GND",
                zone_uuids=(ZONE_GND,),
                covered_fraction_numerator=1,
                covered_fraction_denominator=2,
            ),
            PcbReferencePlaneNetCoverage(
                net="+3V3",
                zone_uuids=(ZONE_OTHER,),
                covered_fraction_numerator=1,
                covered_fraction_denominator=2,
            ),
        ),
    )


def test_connected_mapped_route_with_two_reference_nets_is_reviewable() -> None:
    result = _evaluate(
        tracks=(track(),),
        zones=(zone(ZONE_GND, outline=LEFT_HALF), zone(ZONE_OTHER, net="+3V3", outline=RIGHT_HALF)),
    )

    finding = next(item for item in result.findings if item.rule_id == RULE)
    measurement = result.pcb_reference_plane.entries[0].tracks[0]
    assert result.status == "REVIEW"
    assert measurement.covered_fraction_numerator == 1
    assert measurement.covered_fraction_denominator == 2
    assert not measurement.below_minimum
    assert finding.evidence["expected_reference_net"] == ("GND",)
    assert finding.evidence["alternate_reference_net"] == ("+3V3",)
    assert finding.evidence["expected_net_aggregate_centerline_coverage_nm"] == ("5000000/1",)
    assert finding.evidence["alternate_net_aggregate_centerline_coverage_nm"] == ("5000000/1",)
    assert not any(item.rule_id == BASE_RULE for item in result.findings)


def test_single_reference_net_control_is_quiet() -> None:
    result = _evaluate(
        tracks=(track(),),
        zones=(
            zone(ZONE_GND),
            zone(
                ZONE_OTHER,
                net="+3V3",
                outline=(
                    (20_000_000, 0),
                    (30_000_000, 0),
                    (30_000_000, 10_000_000),
                    (20_000_000, 10_000_000),
                ),
            ),
        ),
    )

    assert result.status == "PASS"
    assert not any(item.rule_id == RULE for item in result.findings)


def test_disconnected_track_components_do_not_aggregate_coverage() -> None:
    result = _evaluate(
        tracks=(
            track("1", start=(0, 5_000_000), end=(5_000_000, 5_000_000)),
            track("2", start=(5_000_000, 5_000_000), end=(10_000_000, 5_000_000)),
        ),
        zones=(zone(ZONE_GND, outline=LEFT_HALF), zone(ZONE_OTHER, net="+3V3", outline=RIGHT_HALF)),
    )

    assert result.status == "PASS"
    assert not any(item.rule_id == RULE for item in result.findings)


def test_one_sided_endpoint_contact_joins_track_component() -> None:
    first = track("1", start=(0, 5_000_000), end=(5_000_000, 5_000_000))
    second = track(
        "2",
        start=(5_000_000, 5_000_000),
        end=(10_000_000, 5_000_000),
        start_tracks=(first.uuid,),
    )
    result = _evaluate(
        tracks=(first, second),
        zones=(zone(ZONE_GND, outline=LEFT_HALF), zone(ZONE_OTHER, net="+3V3", outline=RIGHT_HALF)),
    )

    finding = next(item for item in result.findings if item.rule_id == RULE)
    assert finding.evidence["track_uuids"] == (first.uuid, second.uuid)


def test_one_sided_contact_forms_one_non_overlapping_component() -> None:
    first = track("1")
    second = track("2")
    entry = _transition_entry(
        _mixed_net_track(first.uuid),
        _mixed_net_track(second.uuid, contacts=(first.uuid,)),
    )

    cases = pcb_reference_plane_transition_cases(entry)

    assert len(cases) == 1
    assert cases[0].track_uuids == (first.uuid, second.uuid)


def test_unresolved_endpoint_contact_surfaces_incomplete_review() -> None:
    observed = track("1")
    missing = track("99").uuid
    entry = _transition_entry(_mixed_net_track(observed.uuid, contacts=(missing,)))

    cases = pcb_reference_plane_transition_cases(entry)

    assert any(
        case.alternate_reference_net is None
        and case.track_uuids == (observed.uuid,)
        and any("unmapped track contact" in issue for issue in case.issues)
        for case in cases
    )


def test_unsupported_arc_surfaces_transition_coverage_review() -> None:
    result = _evaluate(
        tracks=(track(geometry="arc"),),
        zones=(zone(ZONE_GND, outline=LEFT_HALF), zone(ZONE_OTHER, net="+3V3", outline=RIGHT_HALF)),
    )

    finding = next(item for item in result.findings if item.rule_id == RULE)
    assert "unsupported arc" in finding.evidence["transition_coverage_issues"][0]
    transition = result.pcb_reference_plane.entries[0].transition_tracks[0]
    assert transition.segment_length_nm is None
    assert not transition.net_coverages


def test_zero_length_segment_cannot_contribute_transition_coverage() -> None:
    zero = track(start=(0, 0), end=(0, 0))
    result = _evaluate(tracks=(zero,), zones=(zone(ZONE_GND),))
    entry = result.pcb_reference_plane.entries[0]
    assert entry.status == "INCOMPLETE"
    assert not entry.tracks and not entry.transition_tracks
    assert any("zero-length" in issue for issue in entry.transition_issues)
    finding = next(item for item in result.findings if item.rule_id == RULE)
    assert "zero-length" in finding.evidence["transition_coverage_issues"][0]


def test_track_segmentation_and_input_order_preserve_transition_finding() -> None:
    tracks = (
        track("1", start=(0, 5_000_000), end=(2_500_000, 5_000_000), end_tracks=(track("2").uuid,)),
        track(
            "2",
            start=(2_500_000, 5_000_000),
            end=(5_000_000, 5_000_000),
            start_tracks=(track("1").uuid,),
            end_tracks=(track("3").uuid,),
        ),
        track(
            "3",
            start=(5_000_000, 5_000_000),
            end=(7_500_000, 5_000_000),
            start_tracks=(track("2").uuid,),
            end_tracks=(track("4").uuid,),
        ),
        track(
            "4",
            start=(7_500_000, 5_000_000),
            end=(10_000_000, 5_000_000),
            start_tracks=(track("3").uuid,),
        ),
    )
    zones = (zone(ZONE_GND, outline=LEFT_HALF), zone(ZONE_OTHER, net="+3V3", outline=RIGHT_HALF))
    ordered = _evaluate(tracks=tracks, zones=zones)
    reversed_items = _evaluate(tracks=tuple(reversed(tracks)), zones=zones)

    ordered_finding = next(item for item in ordered.findings if item.rule_id == RULE)
    reversed_finding = next(item for item in reversed_items.findings if item.rule_id == RULE)
    assert (
        ordered_finding.evidence["snapshot_sha256"] != reversed_finding.evidence["snapshot_sha256"]
    )
    assert ordered_finding.subject == reversed_finding.subject
    assert ordered_finding.message == reversed_finding.message
    assert dict(ordered_finding.evidence) | {"snapshot_sha256": ()} == dict(
        reversed_finding.evidence
    ) | {"snapshot_sha256": ()}
    assert ordered_finding.evidence["track_uuids"] == tuple(item.uuid for item in tracks)
    assert ordered_finding.evidence["expected_net_aggregate_centerline_coverage_nm"] == (
        "5000000/1",
    )
    assert ordered_finding.evidence["alternate_net_aggregate_centerline_coverage_nm"] == (
        "5000000/1",
    )


def test_project_can_disable_only_the_transition_review() -> None:
    specification = mapping(requirement(transition_minimum_aggregate_coverage_um=2))
    observed = snapshot(
        track(),
        zones=(zone(ZONE_GND, outline=LEFT_HALF), zone(ZONE_OTHER, net="+3V3", outline=RIGHT_HALF)),
    )
    result = evaluate(
        "synthetic-reference-transition",
        coach("synthetic-reference-transition"),
        DesignLintPolicy(
            pcb_reference_plane_map=specification,
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE,
                    mode="off",
                    reason="synthetic reviewed isolation exception",
                ),
            ),
        ),
        pcb_reference_plane_coverage=report(specification, observed),
    )

    finding = next(item for item in result.findings if item.rule_id == RULE)
    assert finding.disposition == "RULE_OFF"


def test_transition_review_can_run_while_base_coverage_rule_is_off() -> None:
    specification = mapping(requirement(transition_minimum_aggregate_coverage_um=2))
    observed = snapshot(
        track(),
        zones=(zone(ZONE_GND, outline=LEFT_HALF), zone(ZONE_OTHER, net="+3V3", outline=RIGHT_HALF)),
    )
    result = evaluate(
        "synthetic-reference-transition",
        coach("synthetic-reference-transition"),
        DesignLintPolicy(
            pcb_reference_plane_map=specification,
            rules=(
                DesignLintRuleOverride(
                    rule_id=BASE_RULE,
                    mode="off",
                    reason="coverage ratio is intentionally out of scope",
                ),
            ),
        ),
        pcb_reference_plane_coverage=report(specification, observed),
    )

    finding = next(item for item in result.findings if item.rule_id == RULE)
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
