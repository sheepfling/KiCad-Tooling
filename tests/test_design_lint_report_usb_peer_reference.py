"""USB peer-reference candidate source rows bind report findings exactly."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.models import ComponentContract, DesignLintReport
from tests.usb_peer_reference_support import lint_report, usb_data_map, usb_peer_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def test_schema_22_retains_usb_path_policy_and_endpoint_source() -> None:
    report = lint_report(usb_peer_netlist())

    assert report.schema_version == "60"
    coverage = report.usb_peer_reference_coverage
    assert coverage is not None
    assert coverage.candidate_sources is not None
    assert len(coverage.candidate_sources) == 1
    source = coverage.candidate_sources[0]
    assert source.path.identity == (
        "J1",
        "U1",
        "USB_GND",
        "BOARD_GND",
        "USB 2.0 data",
        "USB 2.0 data",
        None,
    )
    assert source.reference_policy_state == "no_data_path_map"
    assert source.reference_component_observations == ()
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_usb_finding_must_match_the_retained_source_projection() -> None:
    report = lint_report(usb_peer_netlist())
    payload = json.loads(report.model_dump_json())
    finding = next(
        item for item in payload["findings"] if item["rule_id"] == "bus.usb_peer_reference_review"
    )
    finding["evidence"]["USB_D+_link"] = ["J1.1 / U1.1=SUBSTITUTED_NET"]

    with pytest.raises(
        ValueError,
        match="USB peer-reference findings must match retained source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_usb_source_retains_components_observed_on_both_reference_nets() -> None:
    base = usb_peer_netlist()
    observed = base.model_copy(
        update={
            "components": {
                **base.components,
                "JP1": ComponentContract(value="0R", footprint="Synthetic:SJ2"),
            },
            "nets": {
                **base.nets,
                "USB_GND": ("J1.3", "JP1.1"),
                "BOARD_GND": ("U1.3", "JP1.2"),
            },
            "component_symbols": {
                **base.component_symbols,
                "JP1": "Jumper:SolderJumper_2_Open",
            },
            "pin_functions": {
                **base.pin_functions,
                "JP1.1": "PAD_A",
                "JP1.2": "PAD_B",
            },
            "pin_electrical_types": {
                **base.pin_electrical_types,
                "JP1.1": "passive",
                "JP1.2": "passive",
            },
            "component_pin_numbers": {
                **base.component_pin_numbers,
                "JP1": ("1", "2"),
            },
        }
    )
    report = lint_report(observed)

    coverage = report.usb_peer_reference_coverage
    assert coverage is not None
    assert coverage.candidate_sources is not None
    source = coverage.candidate_sources[0]
    assert len(source.reference_component_observations) == 1
    observation = source.reference_component_observations[0]
    assert observation.reference == "JP1"
    assert tuple((item.pin, item.net) for item in observation.pin_assignments) == (
        ("JP1.1", "USB_GND"),
        ("JP1.2", "BOARD_GND"),
    )
    finding = next(
        item for item in report.findings if item.rule_id == "bus.usb_peer_reference_review"
    )
    assert finding.evidence["USB_components_with_pins_on_both_reference_nets"] == (
        (
            "JP1: Jumper:SolderJumper_2_Open; value=0R; footprint=Synthetic:SJ2; "
            "DNP metadata=not listed; exact normalized schematic-netlist pin assignments: "
            "JP1.1 (function=PAD_A, type=passive)=USB_GND; "
            "JP1.2 (function=PAD_B, type=passive)=BOARD_GND"
        ),
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_usb_candidate_source_must_match_the_report_path_and_map_state() -> None:
    report = lint_report(usb_peer_netlist(), path_map=usb_data_map())
    payload = json.loads(report.model_dump_json())
    coverage = payload["usb_peer_reference_coverage"]
    coverage["candidate_sources"][0]["path"]["phy_reference_net"] = "SUBSTITUTED_GND"

    with pytest.raises(ValueError, match="USB candidate sources must match retained path coverage"):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload = json.loads(report.model_dump_json())
    payload["usb_peer_reference_coverage"]["candidate_sources"][0]["reference_policy_state"] = (
        "no_data_path_map"
    )
    with pytest.raises(
        ValueError, match="USB candidate policy state must match the retained map hash"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_22_requires_usb_sources_and_schema_21_remains_readable() -> None:
    report = lint_report(usb_peer_netlist())
    current_payload = json.loads(report.model_dump_json())
    current_payload["usb_peer_reference_coverage"].pop("candidate_sources")

    with pytest.raises(
        ValueError,
        match=r"schema v22\+ requires USB peer-reference candidate sources",
    ):
        DesignLintReport.model_validate_json(json.dumps(current_payload))

    legacy_payload = json.loads(report.model_dump_json())
    legacy_payload["schema_version"] = "21"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_payload["usb_peer_reference_coverage"].pop("candidate_sources")
    restored_legacy = DesignLintReport.model_validate_json(json.dumps(legacy_payload))

    assert restored_legacy.schema_version == "21"
    assert restored_legacy.usb_peer_reference_coverage is not None
    assert restored_legacy.usb_peer_reference_coverage.candidate_sources is None
