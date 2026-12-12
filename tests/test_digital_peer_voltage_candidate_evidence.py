"""Source-bound evidence regressions for digital-peer voltage review findings."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_digital_peer_voltage_candidate_evidence import (
    DigitalPeerVoltageCandidate,
    DigitalPeerVoltageFindingEvidence,
    DigitalPeerVoltageScanEvidence,
    project_digital_peer_voltage_evidence,
)
from kicad_tooling.hwrepo.design_lint_serial_peer_candidates import serial_voltage_candidates
from kicad_tooling.hwrepo.digital_peer_voltage_scan import scan_digital_peer_voltage_reviews
from kicad_tooling.hwrepo.digital_peer_voltage_types import DigitalPeerVoltageLintContext
from tests.design_lint_fixtures import serial_peer_voltage_netlist, spi_peer_voltage_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


def _source(interface: Literal["SPI", "serial"]) -> DigitalPeerVoltageFindingEvidence:
    observed = spi_peer_voltage_netlist() if interface == "SPI" else serial_peer_voltage_netlist()
    scope = DigitalPeerVoltageLintContext(
        state="required",
        source_path="electrical/digital-peer-voltage.toml",
        source_sha256="a" * 64,
    )
    scan = scan_digital_peer_voltage_reviews(observed)
    scan_evidence = DigitalPeerVoltageScanEvidence(observed, scope, scan)
    peer = next(item for item in scan.reviews if item.interface == interface)
    return DigitalPeerVoltageFindingEvidence(scan_evidence, peer)


@pytest.mark.parametrize(
    ("interface", "rule_id", "assignment_key"),
    [
        pytest.param("SPI", "bus.spi_peer_voltage_review", "shared_SPI_pin_assignments", id="spi"),
        pytest.param(
            "serial",
            "bus.serial_peer_voltage_review",
            "shared_serial_pin_assignments",
            id="serial",
        ),
    ],
)
def test_digital_peer_voltage_projection_retains_current_sources_and_wire_fields(
    interface: Literal["SPI", "serial"],
    rule_id: str,
    assignment_key: str,
) -> None:
    source = _source(interface)
    projection = project_digital_peer_voltage_evidence(source)
    candidate = DigitalPeerVoltageCandidate.from_source_evidence(
        source,
        subject=f"U1 -> U2: {interface} voltage review",
        message="Review device limits.",
    )
    peer = source.peer
    expected_links = tuple(
        f"{link.net}: {link.output_pin} ({link.output_function}, {link.output_type}) -> "
        f"{link.input_pin} ({link.input_function}, {link.input_type})"
        for link in peer.links
    )

    assert projection.rule_id == rule_id
    assert dict(projection.evidence) == {
        "output_component": ("U1",),
        "input_component": ("U2",),
        "output_supply_net": ("+5V",),
        "output_supply_label_value": ("5 V",),
        "input_supply_net": ("+3V3",),
        "input_supply_label_value": ("3.3 V",),
        assignment_key: expected_links,
        "authored_voltage_map_state": ("required",),
        "electrical_contract_path": ("electrical/digital-peer-voltage.toml",),
        "electrical_contract_sha256": ("a" * 64,),
    }
    assert candidate.source_evidence is source
    assert candidate.rule_id == rule_id
    assert candidate.evidence == projection.evidence


@pytest.mark.parametrize("interface", ["SPI", "serial"])
def test_scan_capture_rejects_a_scan_from_different_native_inputs(
    interface: Literal["SPI", "serial"],
) -> None:
    source = _source(interface)
    stale_scan = source.scan_evidence.scan
    changed = (
        spi_peer_voltage_netlist(output_rail="+4V")
        if interface == "SPI"
        else serial_peer_voltage_netlist(output_rail="+4V")
    )

    with pytest.raises(ValueError, match="does not match its exact source inputs"):
        DigitalPeerVoltageScanEvidence(changed, source.scan_evidence.scope, stale_scan)


def test_finding_rejects_a_peer_from_another_protocol_scan() -> None:
    spi = _source("SPI")
    serial = _source("serial")

    with pytest.raises(ValueError, match="must belong to its exact source scan"):
        DigitalPeerVoltageFindingEvidence(spi.scan_evidence, serial.peer)


def test_serial_peer_adapter_retains_its_exact_scan_source() -> None:
    source = _source("serial")

    candidates = serial_voltage_candidates(
        source.scan_evidence.observed,
        source.scan_evidence.scope,
        source.scan_evidence.scan,
    )

    assert len(candidates) == 1
    finding = candidates[0]
    assert isinstance(finding, DigitalPeerVoltageCandidate)
    assert finding.source_evidence.scan_evidence.observed is source.scan_evidence.observed
    assert finding.source_evidence.scan_evidence.scan is source.scan_evidence.scan
    assert finding.source_evidence.peer == source.peer


@pytest.mark.parametrize("interface", ["SPI", "serial"])
def test_projection_rejects_netlist_mutated_after_scan_capture(
    interface: Literal["SPI", "serial"],
) -> None:
    source = _source(interface)
    net_name = next(iter(source.scan_evidence.observed.nets))
    original_pins = source.scan_evidence.observed.nets[net_name]
    source.scan_evidence.observed.nets[net_name] = (*original_pins, "U99.1")

    with pytest.raises(ValueError, match="stale against the source netlist"):
        project_digital_peer_voltage_evidence(source)


@pytest.mark.parametrize("interface", ["SPI", "serial"])
def test_same_voltage_source_is_a_quiet_valid_control(
    interface: Literal["SPI", "serial"],
) -> None:
    observed = (
        spi_peer_voltage_netlist(output_rail="+3V3", input_rail="+3V3")
        if interface == "SPI"
        else serial_peer_voltage_netlist(output_rail="+3V3", input_rail="+3V3")
    )
    scope = DigitalPeerVoltageLintContext(state="not_configured")
    scan = scan_digital_peer_voltage_reviews(observed)
    captured = DigitalPeerVoltageScanEvidence(observed, scope, scan)

    assert not captured.scan.reviews
    assert captured.scope.state == "not_configured"


@pytest.mark.parametrize("interface", ["SPI", "serial"])
def test_source_scan_is_stable_under_net_mapping_order(
    interface: Literal["SPI", "serial"],
) -> None:
    observed = spi_peer_voltage_netlist() if interface == "SPI" else serial_peer_voltage_netlist()
    reordered = observed.model_copy(update={"nets": dict(reversed(tuple(observed.nets.items())))})
    source = _source(interface)
    scope = source.scan_evidence.scope
    original_projection = project_digital_peer_voltage_evidence(source)
    reordered_scan = scan_digital_peer_voltage_reviews(reordered)
    reordered_evidence = DigitalPeerVoltageScanEvidence(reordered, scope, reordered_scan)
    peer = next(item for item in reordered_scan.reviews if item.interface == interface)

    assert reordered_scan == source.scan_evidence.scan
    assert (
        project_digital_peer_voltage_evidence(
            DigitalPeerVoltageFindingEvidence(reordered_evidence, peer)
        )
        == original_projection
    )


def test_unconfigured_voltage_map_keeps_only_its_explicit_state() -> None:
    source = _source("SPI")
    unconfigured = DigitalPeerVoltageLintContext(state="not_configured")
    scan = scan_digital_peer_voltage_reviews(source.scan_evidence.observed)
    evidence = DigitalPeerVoltageFindingEvidence(
        DigitalPeerVoltageScanEvidence(source.scan_evidence.observed, unconfigured, scan),
        source.peer,
    )

    projection = project_digital_peer_voltage_evidence(evidence)

    assert projection.evidence["authored_voltage_map_state"] == ("not_configured",)
    assert "electrical_contract_path" not in projection.evidence
    assert "electrical_contract_sha256" not in projection.evidence
