"""Authored thermal-pad via counts use exact native connectivity and geometry."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.design_lint_pcb_report import pcb_coverage_report_lines
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_thermal_via_checks import assess_pcb_thermal_via_layer_span
from kicad_tooling.hwrepo.pcb_thermal_via_models import (
    PcbThermalViaCoverageReport,
    PcbThermalViaMeasurement,
    thermal_via_pad_copper_request_set,
)
from kicad_tooling.hwrepo.pcb_thermal_vias import pcb_thermal_via_entries
from tests.pcb_thermal_vias_support import mapping, requirement, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_disconnected_nearby_and_connected_out_of_radius_vias_do_not_count() -> None:
    evidence = snapshot(
        (
            (20_000, 0, "F.Cu", "In1.Cu", False),
            (500_000, 0, "F.Cu", "In1.Cu", True),
            (25_000, 0, "F.Cu", "B.Cu", True),
        )
    )

    (entry,) = pcb_thermal_via_entries(mapping(), evidence)

    assert entry.status == "INCOMPLETE"
    assert len(entry.measurements) == 3
    assert any("has 0 native-connected vias" in issue for issue in entry.issues)
    assert (
        sum(
            item.connected_to_pad_component
            and item.within_authored_radius
            and {item.start_layer.casefold(), item.end_layer.casefold()} == {"f.cu", "in1.cu"}
            for item in entry.measurements
        )
        == 0
    )


def test_local_connected_required_span_passes_and_nearby_open_via_is_excluded() -> None:
    evidence = snapshot(
        (
            (50_000, 0, "F.Cu", "In1.Cu", True),
            (10_000, 0, "F.Cu", "In1.Cu", False),
        )
    )

    (entry,) = pcb_thermal_via_entries(mapping(), evidence)

    assert entry.status == "COMPLETE"
    (measured_connected, measured_open) = entry.measurements
    assert measured_connected.connected_to_pad_component
    assert not measured_open.connected_to_pad_component


def test_typed_span_assessment_drives_coverage_and_report_counts() -> None:
    authored = mapping(
        requirement(
            minimum=2,
            minimum_vias_inside_pad_copper=2,
            minimum_vias_fully_contained_in_pad_copper=1,
        )
    )
    requests = thermal_via_pad_copper_request_set(authored)
    evidence = snapshot(
        (
            (10_000, 0, "F.Cu", "In1.Cu", True),
            (20_000, 0, "In1.Cu", "F.Cu", True),
        ),
        pad_copper_requests=requests,
        center_inside_by_via=(True, True),
        copper_contained_by_via=(True, False),
    )

    (entry,) = pcb_thermal_via_entries(authored, evidence)
    (span,) = entry.required_layer_spans
    assessment = assess_pcb_thermal_via_layer_span(
        requirement_id=entry.id,
        pad=entry.pad,
        measurements=entry.measurements,
        span=span,
    )
    report = PcbThermalViaCoverageReport(
        status="COMPLETE",
        mode="review",
        map_sha256="a" * 64,
        board_path="build/synthetic.kicad_pcb",
        board_sha256="b" * 64,
        snapshot_path="build/synthetic-snapshot.json",
        snapshot_sha256="c" * 64,
        probe_sha256="d" * 64,
        kicad_version="10.0.5",
        image="example.invalid/kicad:10.0.5",
        netlist_sha256="e" * 64,
        entries=(entry,),
    )
    rendered = pcb_coverage_report_lines(
        DesignLintReport(
            status="PASS",
            project_id="synthetic-thermal-via-report",
            source_hashes={"build/synthetic.kicad_pcb": "b" * 64},
            netlist_sha256="e" * 64,
            pcb_thermal_via_coverage=report,
        )
    )

    assert entry.status == "COMPLETE"
    assert assessment.requirement_id == entry.id
    assert assessment.pad == entry.pad
    assert assessment.qualifying_via_count == 2
    assert assessment.center_inside_pad_copper_count == 2
    assert assessment.fully_contained_via_count == 1
    assert (
        "    F.Cu to In1.Cu: 2 connected within radius and size "
        "(no authored size minimum); 2 required; 2 center-inside; 2 required; "
        "1 full-diameter; 1 required"
    ) in rendered
    assert any(
        line.strip() == "Via coverage does not calculate temperature or establish thermal adequacy."
        for line in rendered
    )


@pytest.mark.parametrize(
    ("pad_net", "footprint", "dnp"),
    (
        ("ALT_GND", "Synthetic:QFN", False),
        ("GND", "Synthetic:Other", False),
        ("GND", "Synthetic:QFN", True),
    ),
)
def test_identity_or_population_mismatch_is_incomplete(
    pad_net: str, footprint: str, dnp: bool
) -> None:
    (entry,) = pcb_thermal_via_entries(
        mapping(),
        snapshot(
            ((10_000, 0, "F.Cu", "In1.Cu", True),), pad_net=pad_net, footprint=footprint, dnp=dnp
        ),
    )

    assert entry.status == "INCOMPLETE"


def test_absent_pad_and_unavailable_copper_layer_are_incomplete() -> None:
    (absent,) = pcb_thermal_via_entries(mapping(), snapshot((), pad_present=False))
    (missing_layer,) = pcb_thermal_via_entries(mapping(), snapshot((), layers=("F.Cu", "B.Cu")))

    assert absent.status == "INCOMPLETE"
    assert "is absent" in absent.issues[0]
    assert missing_layer.status == "INCOMPLETE"
    assert any("absent from the native copper stack" in issue for issue in missing_layer.issues)


def test_radius_boundary_is_inclusive_and_reordering_is_deterministic() -> None:
    mapped = mapping(requirement(radius_um=100, minimum=2))
    evidence = snapshot(
        (
            (100_000, 0, "F.Cu", "In1.Cu", True),
            (0, 100_000, "In1.Cu", "F.Cu", True),
        )
    )
    reordered = evidence.model_copy(update={"vias": tuple(reversed(evidence.vias))})

    (first,) = pcb_thermal_via_entries(mapped, evidence)
    (second,) = pcb_thermal_via_entries(mapped, reordered)

    assert first.status == "COMPLETE"
    assert first.measurements == second.measurements


def test_authored_radius_change_changes_coverage() -> None:
    evidence = snapshot(((50_000, 0, "F.Cu", "In1.Cu", True),))
    (baseline,) = pcb_thermal_via_entries(mapping(requirement(radius_um=100)), evidence)
    (stricter,) = pcb_thermal_via_entries(mapping(requirement(radius_um=49)), evidence)

    assert baseline.status == "COMPLETE"
    assert stricter.status == "INCOMPLETE"
    assert baseline.measurements[0].center_distance_squared_nm2 == 50_000**2
    assert stricter.measurements[0].center_distance_squared_nm2 == 50_000**2


@pytest.mark.parametrize(
    ("diameter_nm", "drill_nm", "expected_status"),
    (
        (600_000, 300_000, "COMPLETE"),
        (599_999, 300_000, "INCOMPLETE"),
        (600_000, 299_999, "INCOMPLETE"),
    ),
    ids=("exact-size-boundary", "diameter-below-minimum", "drill-below-minimum"),
)
def test_authored_via_size_minima_are_inclusive_and_deterministic(
    diameter_nm: int,
    drill_nm: int,
    expected_status: str,
) -> None:
    mapped = mapping(requirement(minimum_diameter_um=600, minimum_drill_um=300, minimum=1))
    evidence = snapshot(
        ((50_000, 0, "F.Cu", "In1.Cu", True),),
        diameter_nm=diameter_nm,
        drill_nm=drill_nm,
    )
    reordered = evidence.model_copy(update={"vias": tuple(reversed(evidence.vias))})

    (entry,) = pcb_thermal_via_entries(mapped, evidence)
    (reordered_entry,) = pcb_thermal_via_entries(mapped, reordered)

    assert entry.status == expected_status
    assert entry == reordered_entry
    (measurement,) = entry.measurements
    assert measurement.diameter_nm == diameter_nm
    assert measurement.drill_nm == drill_nm
    if expected_status == "INCOMPLETE":
        assert "meeting authored via size" in entry.issues[0]


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
def test_authored_pad_copper_minimum_separates_fault_and_control() -> None:
    authored = mapping(requirement(minimum=2, minimum_vias_inside_pad_copper=2))
    requests = thermal_via_pad_copper_request_set(authored)
    assert requests is not None
    vias = (
        (40_000, 0, "F.Cu", "In1.Cu", True),
        (50_000, 0, "F.Cu", "In1.Cu", True),
    )
    fault = snapshot(
        vias,
        pad_copper_requests=requests,
        center_inside_by_via=(True, False),
    )
    control = snapshot(
        vias,
        pad_copper_requests=requests,
        center_inside_by_via=(True, True),
    )

    (fault_entry,) = pcb_thermal_via_entries(authored, fault)
    (control_entry,) = pcb_thermal_via_entries(authored, control)

    assert fault_entry.status == "INCOMPLETE"
    assert any("centers lie inside mapped pad copper" in issue for issue in fault_entry.issues)
    assert control_entry.status == "COMPLETE"
    assert tuple(item.center_inside_pad_copper for item in fault_entry.measurements) == (
        True,
        False,
    )


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
def test_full_via_copper_containment_is_stricter_than_center_containment() -> None:
    authored = mapping(
        requirement(
            minimum=3,
            minimum_vias_inside_pad_copper=3,
            minimum_vias_fully_contained_in_pad_copper=3,
        )
    )
    requests = thermal_via_pad_copper_request_set(authored)
    assert requests is not None
    vias = (
        (40_000, 0, "F.Cu", "In1.Cu", True),
        (50_000, 0, "F.Cu", "In1.Cu", True),
        (60_000, 0, "F.Cu", "In1.Cu", True),
    )
    evidence = snapshot(
        vias,
        pad_copper_requests=requests,
        center_inside_by_via=(True, True, True),
        copper_contained_by_via=(True, True, False),
    )
    (entry,) = pcb_thermal_via_entries(authored, evidence)

    assert entry.status == "INCOMPLETE"
    assert any(
        "full copper diameter fits inside mapped pad copper" in issue for issue in entry.issues
    )
    assert tuple(item.center_inside_pad_copper for item in entry.measurements) == (
        True,
        True,
        True,
    )
    assert (
        sum(item.copper_fully_contained_in_pad_copper is True for item in entry.measurements) == 2
    )
    assert (
        sum(item.copper_fully_contained_in_pad_copper is False for item in entry.measurements) == 1
    )
    control = snapshot(
        vias,
        pad_copper_requests=requests,
        center_inside_by_via=(True, True, True),
        copper_contained_by_via=(True, True, True),
    )
    (control_entry,) = pcb_thermal_via_entries(authored, control)
    assert control_entry.status == "COMPLETE"


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
def test_authored_via_copper_edge_margin_uses_inclusive_native_clearance() -> None:
    authored = mapping(
        requirement(
            minimum=3,
            minimum_vias_fully_contained_in_pad_copper=2,
            minimum_via_copper_edge_margin_um=700,
        )
    )
    requests = thermal_via_pad_copper_request_set(authored)
    assert requests is not None
    vias = (
        (40_000, 0, "F.Cu", "In1.Cu", True),
        (50_000, 0, "F.Cu", "In1.Cu", True),
        (60_000, 0, "F.Cu", "In1.Cu", True),
    )
    fault = snapshot(
        vias,
        pad_copper_requests=requests,
        center_inside_by_via=(True, True, True),
        copper_contained_by_via=(True, True, True),
        copper_edge_clearances_by_via=(699_999, 700_000, 0),
    )
    control = snapshot(
        vias,
        pad_copper_requests=requests,
        center_inside_by_via=(True, True, True),
        copper_contained_by_via=(True, True, True),
        copper_edge_clearances_by_via=(700_000, 700_000, 0),
    )

    (fault_entry,) = pcb_thermal_via_entries(authored, fault)
    (control_entry,) = pcb_thermal_via_entries(authored, control)

    assert fault_entry.status == "INCOMPLETE"
    assert any("at least 700 um of edge margin" in issue for issue in fault_entry.issues)
    assert control_entry.status == "COMPLETE"
    assert sorted(item.via_copper_edge_clearance_nm for item in control_entry.measurements) == [
        0,
        700_000,
        700_000,
    ]


def test_via_copper_edge_margin_requires_full_containment_count() -> None:
    with pytest.raises(ValidationError, match="edge margin requires a full-copper"):
        requirement(minimum_via_copper_edge_margin_um=1)


def test_via_edge_clearance_measurement_requires_full_containment() -> None:
    with pytest.raises(ValidationError, match="edge clearance requires full containment"):
        PcbThermalViaMeasurement(
            via_id="a" * 64,
            net=None,
            start_layer="F.Cu",
            end_layer="In1.Cu",
            multiplicity=1,
            diameter_nm=600_000,
            drill_nm=300_000,
            center_distance_squared_nm2=0,
            within_authored_radius=True,
            connected_to_pad_component=True,
            via_copper_edge_clearance_nm=0,
        )


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
def test_edge_margin_requires_schema_18_and_explicit_native_measurement() -> None:
    authored = mapping(
        requirement(
            minimum_vias_fully_contained_in_pad_copper=1,
            minimum_via_copper_edge_margin_um=700,
        )
    )
    requests = thermal_via_pad_copper_request_set(authored)
    assert requests is not None
    evidence = snapshot(
        ((40_000, 0, "F.Cu", "In1.Cu", True),),
        pad_copper_requests=requests,
        center_inside_by_via=(True,),
        copper_contained_by_via=(True,),
        copper_edge_clearances_by_via=(700_000,),
    )
    old_schema = evidence.model_copy(update={"schema_version": "17"})
    raw_without_measurement = evidence.model_dump(mode="python")
    del raw_without_measurement["thermal_via_pad_copper_observations"][0]["via_observations"][0][
        "via_copper_edge_clearance_nm"
    ]

    (old_schema_entry,) = pcb_thermal_via_entries(authored, old_schema)
    assert old_schema_entry.status == "INCOMPLETE"
    assert any("no source-matched native pad-copper" in issue for issue in old_schema_entry.issues)
    with pytest.raises(ValidationError, match="schema v18 requires via-copper edge-clearance"):
        PcbConnectivitySnapshot.model_validate(raw_without_measurement)


def test_pad_copper_requirement_rejects_missing_or_stale_native_requests() -> None:
    authored = mapping(requirement(minimum_vias_inside_pad_copper=1))
    no_probe = snapshot(((40_000, 0, "F.Cu", "In1.Cu", True),))
    requests = thermal_via_pad_copper_request_set(authored)
    assert requests is not None
    source_matched = snapshot(
        ((40_000, 0, "F.Cu", "In1.Cu", True),),
        pad_copper_requests=requests,
        center_inside_by_via=(True,),
    )
    stale = source_matched.model_copy(update={"thermal_via_pad_copper_requests_sha256": "d" * 64})

    (missing_entry,) = pcb_thermal_via_entries(authored, no_probe)
    (stale_entry,) = pcb_thermal_via_entries(authored, stale)

    assert missing_entry.status == "INCOMPLETE"
    assert any("no source-matched native pad-copper" in issue for issue in missing_entry.issues)
    assert stale_entry.status == "INCOMPLETE"


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
def test_full_copper_requirement_rejects_center_only_snapshot_schema() -> None:
    authored = mapping(requirement(minimum_vias_fully_contained_in_pad_copper=1))
    requests = thermal_via_pad_copper_request_set(authored)
    assert requests is not None
    center_only = snapshot(
        ((40_000, 0, "F.Cu", "In1.Cu", True),),
        pad_copper_requests=requests,
        center_inside_by_via=(True,),
    ).model_copy(update={"schema_version": "16"})

    (entry,) = pcb_thermal_via_entries(authored, center_only)

    assert entry.status == "INCOMPLETE"
    assert any("no source-matched native pad-copper" in issue for issue in entry.issues)


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
def test_pad_copper_native_request_is_opt_in_and_threshold_independent() -> None:
    baseline = thermal_via_pad_copper_request_set(mapping())
    lower = thermal_via_pad_copper_request_set(
        mapping(requirement(minimum_vias_inside_pad_copper=1))
    )
    higher = thermal_via_pad_copper_request_set(
        mapping(requirement(minimum_vias_inside_pad_copper=3))
    )
    full = thermal_via_pad_copper_request_set(
        mapping(requirement(minimum_vias_fully_contained_in_pad_copper=1))
    )
    stricter_full = thermal_via_pad_copper_request_set(
        mapping(requirement(minimum_vias_fully_contained_in_pad_copper=3))
    )
    margin_700 = thermal_via_pad_copper_request_set(
        mapping(
            requirement(
                minimum_vias_fully_contained_in_pad_copper=2,
                minimum_via_copper_edge_margin_um=700,
            )
        )
    )
    margin_701 = thermal_via_pad_copper_request_set(
        mapping(
            requirement(
                minimum_vias_fully_contained_in_pad_copper=2,
                minimum_via_copper_edge_margin_um=701,
            )
        )
    )

    assert baseline is None
    assert lower is not None and higher is not None
    assert full is not None and stricter_full is not None
    assert margin_700 is not None and margin_701 is not None
    assert model_json_bytes(lower) == model_json_bytes(higher)
    assert model_json_bytes(full) == model_json_bytes(stricter_full)
    assert model_json_bytes(margin_700) == model_json_bytes(margin_701)
