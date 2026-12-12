"""Typed source and report projections for connector peer-pin findings."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_comparison_scope_types import ConnectorComparisonScope
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorMappedPinEvidence
from kicad_tooling.hwrepo.connector_peer_candidate_evidence import (
    ConnectorPeerPinAssignmentCandidate,
    ConnectorPeerPinAssignmentFindingEvidence,
    ConnectorPeerPinAssignmentScanEvidence,
    RepeatedConnectorPinCandidate,
    RepeatedConnectorPinFindingEvidence,
    RepeatedConnectorPinScanEvidence,
    project_repeated_connector_pin_evidence,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_open_part_id_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


def _mapped_supply_source() -> RepeatedConnectorPinFindingEvidence:
    references = ("J1", "J2")
    nets = {"+5V": ("J1.1",), "VDD_AUX": ("J2.1",)}
    observed = NetlistContract(
        components={},
        nets=nets,
        component_symbols={reference: "Synthetic:TwoPort" for reference in references},
        component_pin_numbers={reference: ("1",) for reference in references},
        pin_functions={"J1.1": "Pin_1", "J2.1": "Pin_1"},
    )
    reviewed_pins = {
        pin: ConnectorMappedPinEvidence(
            interface_pin_number="1",
            interface_signal="VDD",
            component_pin=pin,
            role="supply",
            voltage_domain="SYSTEM",
            symbol_function="Pin_1",
            nets=(net,),
        )
        for pin, net in (("J1.1", "+5V"), ("J2.1", "VDD_AUX"))
    }
    supply_groups = {
        reference: ConnectorComparisonScope(
            group="main_rails",
            basis="Project-reviewed supply comparison",
        )
        for reference in references
    }
    scan = RepeatedConnectorPinScanEvidence(
        observed=observed,
        reviewed_connector_pins=reviewed_pins,
        declared_references=references,
        supply_comparison_groups=supply_groups,
    )
    return RepeatedConnectorPinFindingEvidence(
        scan=scan,
        group=scan.groups[0],
    )


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_repeated_pin_candidate_retains_scan_and_reviewed_role_context() -> None:
    source = _mapped_supply_source()

    candidate = RepeatedConnectorPinCandidate.from_source_evidence(
        source,
        subject="Synthetic:TwoPort: VDD",
        message="Review the intended supply topology.",
    )

    assert candidate.source_evidence is source
    assert candidate.rule_id == "connector.repeated_pin_function"
    assert candidate.evidence == {
        "J1.1": ("+5V",),
        "J2.1": ("VDD_AUX",),
        "supply_comparison_group": ("main_rails",),
        "supply_comparison_basis": (
            "J1: main_rails; Project-reviewed supply comparison",
            "J2: main_rails; Project-reviewed supply comparison",
        ),
        "role_classification_sources": (
            (
                "J1.1: project interface catalog role=supply; voltage_domain=SYSTEM; "
                "native symbol function=Pin_1"
            ),
            (
                "J2.1: project interface catalog role=supply; voltage_domain=SYSTEM; "
                "native symbol function=Pin_1"
            ),
        ),
        "reviewed_voltage_domain": ("SYSTEM",),
    }
    with pytest.raises(TypeError):
        source.pin_assignments["J1.1"] = ("CHANGED",)  # type: ignore[index]
    assert project_repeated_connector_pin_evidence(source).evidence == candidate.evidence


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_repeated_pin_evidence_rejects_a_group_from_another_netlist() -> None:
    source = _mapped_supply_source()
    changed = source.scan.observed.model_copy(
        update={"nets": {"+3V3": ("J1.1",), "VDD_AUX": ("J2.1",)}}
    )
    changed_scan = RepeatedConnectorPinScanEvidence(
        observed=changed,
        reviewed_connector_pins=source.scan.reviewed_connector_pins,
        declared_references=source.scan.declared_references,
        supply_comparison_groups=source.scan.supply_comparison_groups,
    )

    with pytest.raises(ValueError, match="exact source scan"):
        replace(source, scan=changed_scan)


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_repeated_pin_projection_revalidates_the_retained_scan_source() -> None:
    source = _mapped_supply_source()
    changed = source.scan.observed.model_copy(
        update={"nets": {"+3V3": ("J1.1",), "VDD_AUX": ("J2.1",)}}
    )
    object.__setattr__(source.scan, "observed", changed)

    with pytest.raises(ValueError, match="stale against the source netlist"):
        project_repeated_connector_pin_evidence(source)


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_repeated_pin_candidate_explains_compound_supply_category_match() -> None:
    references = ("J1", "J2")
    observed = NetlistContract(
        components={},
        nets={"USB_SUPPLY": ("J1.1",), "SERIAL_SUPPLY": ("J2.1",)},
        component_symbols={reference: "Synthetic:TwoPort" for reference in references},
        component_pin_numbers={reference: ("1",) for reference in references},
        pin_functions={"J1.1": "USB_VBUS", "J2.1": "SERIAL_VBUS"},
    )
    scan = RepeatedConnectorPinScanEvidence(
        observed=observed,
        reviewed_connector_pins={},
        declared_references=references,
    )
    source = RepeatedConnectorPinFindingEvidence(
        scan=scan,
        group=scan.groups[0],
    )

    candidate = RepeatedConnectorPinCandidate.from_source_evidence(
        source,
        subject="multiple connector symbols: USB_VBUS",
        message="Review the intended supply topology.",
    )

    assert candidate.evidence["normalized_supply_category"] == ("vbus",)
    assert candidate.evidence["normalized_supply_category_sources"] == (
        "J1.1: native symbol function=USB_VBUS; normalized supply category=vbus",
        "J2.1: native symbol function=SERIAL_VBUS; normalized supply category=vbus",
    )


def test_peer_outlier_candidate_rejects_detached_and_mutated_source_evidence() -> None:
    references = ("J1", "J2", "J3")
    observed = generic_open_part_id_peer_netlist(references=references).model_copy(
        update={
            "nets": {
                "+5V": tuple(f"{reference}.1" for reference in references),
                "NET_A": ("J1.2", "J3.2"),
            }
        }
    )
    peer_groups = {
        reference: ConnectorComparisonScope(
            group="front_panel_ports",
            basis="Project-reviewed peer set",
        )
        for reference in references
    }
    scan = ConnectorPeerPinAssignmentScanEvidence(
        observed=observed,
        peer_assignment_groups=peer_groups,
    )
    finding = next(item for item in scan.outlier_findings if item.peer_identity_basis == "part_id")
    source = ConnectorPeerPinAssignmentFindingEvidence(scan=scan, finding=finding)

    candidate = ConnectorPeerPinAssignmentCandidate.from_source_evidence(
        source,
        subject="PART_ID SYNTHETIC-PASSIVE-PORT-001 pin 2",
        message="Review the open peer contact.",
    )

    assert candidate.source_evidence is source
    assert candidate.source_evidence.finding is finding
    assert candidate.rule_id == "connector.peer_pin_assignment_outlier"
    assert candidate.evidence == {
        "J1.2": ("NET_A",),
        "J2.2": (),
        "J3.2": ("NET_A",),
        "symbol": ("Lint:PassiveGenericPortLeft", "Lint:PassiveGenericPortRight"),
        "pin_number": ("2",),
        "outlier_pins": ("J2.2",),
        "peer_identity_basis": ("part_id",),
        "peer_identity": ("SYNTHETIC-PASSIVE-PORT-001",),
        "peer_symbols": ("Lint:PassiveGenericPortLeft", "Lint:PassiveGenericPortRight"),
        "peer_assignment_group": ("front_panel_ports",),
        "peer_assignment_basis": (
            "J1: front_panel_ports; Project-reviewed peer set",
            "J2: front_panel_ports; Project-reviewed peer set",
            "J3: front_panel_ports; Project-reviewed peer set",
        ),
    }
    with pytest.raises(TypeError):
        finding.assignments["J2.2"] = ("MUTATED",)  # pyright: ignore[reportIndexIssue]
    with pytest.raises(ValueError, match="exact source scan"):
        ConnectorPeerPinAssignmentFindingEvidence(
            scan=scan,
            finding=replace(
                finding,
                assignments={**finding.assignments, "J2.2": ("NET_A",)},
            ),
        )

    observed.nets["NET_A"] = ("J1.2", "J2.2", "J3.2")  # pyright: ignore[reportIndexIssue]
    with pytest.raises(ValueError, match="stale against the source netlist"):
        candidate.source_evidence.validate_source()


def test_peer_divergence_candidate_preserves_missing_function_assignments() -> None:
    observed = NetlistContract(
        components={},
        nets={"SIGNAL_A": ("J1.2",), "SIGNAL_B": ("J2.2",)},
        component_symbols={"J1": "Synthetic:GenericPort", "J2": "Synthetic:GenericPort"},
        component_pin_numbers={"J1": ("2",), "J2": ("2",)},
        pin_functions={"J1.2": "Pin_2", "J2.2": "Pin_2"},
    )
    scan = ConnectorPeerPinAssignmentScanEvidence(observed=observed)
    finding = scan.divergence_findings[0]
    source = ConnectorPeerPinAssignmentFindingEvidence(scan=scan, finding=finding)

    candidate = ConnectorPeerPinAssignmentCandidate.from_source_evidence(
        source,
        subject="Synthetic:GenericPort pin 2",
        message="Review the connector pin assignment.",
    )

    assert candidate.source_evidence is source
    assert candidate.source_evidence.finding is finding
    assert candidate.rule_id == "connector.peer_pin_assignment_divergence"
    assert candidate.evidence == {
        "J1.2": ("SIGNAL_A",),
        "J2.2": ("SIGNAL_B",),
        "symbol": ("Synthetic:GenericPort",),
        "pin_number": ("2",),
        "missing_pin_function_pins": ("J1.2", "J2.2"),
    }
    observed.nets["SIGNAL_B"] = ("J1.2", "J2.2")  # pyright: ignore[reportIndexIssue]
    with pytest.raises(ValueError, match="stale against the source netlist"):
        source.validate_source()
