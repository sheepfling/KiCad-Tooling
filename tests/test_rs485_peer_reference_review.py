"""Deterministic project-mapped RS-485 peer reference regressions."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_rs485_candidates import rs485_peer_reference_candidates
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
)
from kicad_tooling.hwrepo.models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.rs485_heuristics import rs485_checks
from kicad_tooling.hwrepo.rs485_models import Rs485Analysis
from kicad_tooling.hwrepo.rs485_peer_reference_scan import scan_rs485_peer_references
from kicad_tooling.hwrepo.rs485_peer_reference_types import Rs485PeerReferenceContext
from tests.design_lint_fixtures import coach
from tests.rs485_peer_reference_support import (
    evaluate_rs485_peer_reference,
    rs485_peer_reference_fixture,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]

RULE_ID = "bus.rs485_peer_reference_review"
NATIVE_FIXTURES = Path(__file__).parent / "fixtures/design_lint/rs485-peer-reference-native"
_CURRENT_ELECTRICAL_SOURCE = ElectricalContractSourceIdentity(
    path="contracts/electrical.json",
    sha256="a" * 64,
)


def _evaluate(
    project_id: str,
    report_coach: ContractCoachReport,
    policy: DesignLintPolicy,
    *,
    rs485_peer_reference_context: Rs485PeerReferenceContext | None = None,
    electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None,
) -> DesignLintReport:
    return evaluate_rs485_peer_reference(
        project_id,
        report_coach,
        policy,
        context=rs485_peer_reference_context,
        electrical_contract_source_identity=electrical_contract_source_identity,
    )


def _findings(report: DesignLintReport) -> tuple[DesignLintFinding, ...]:
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


def test_shared_mapped_pair_with_split_references_emits_exact_review() -> None:
    _, context, source = rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"}
    )
    scan = scan_rs485_peer_references(context, source)
    report = _evaluate(
        "synthetic-rs485-reference",
        coach(source),
        DesignLintPolicy(),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )
    findings = _findings(report)

    assert scan.recognized_endpoint_count == 3
    assert len(scan.pairs) == 1
    assert scan.pairs[0].disposition == "SPLIT_REFERENCE_REVIEW"
    assert len(findings) == 1
    assert findings[0].mode == "review"
    assert findings[0].evidence == {
        "bus": ("field-bus",),
        "pair": ("pair-a",),
        "line_1": ("RS485_A",),
        "line_2": ("RS485_B",),
        "participants": ("U1", "U2", "U3"),
        "reference_assignments": (
            "U1: U1.5 on GND_A",
            "U2: U2.5 on GND_B",
            "U3: U3.5 on GND_A",
        ),
        "reference_nets": ("GND_A", "GND_B"),
    }
    assert "does not require a common return" in findings[0].message
    coverage = report.rs485_peer_reference_coverage
    assert coverage is not None
    assert coverage.netlist_sha256 == report.netlist_sha256
    assert coverage.authored_map_path == "contracts/electrical.json"
    assert coverage.authored_map_source_sha256 == "a" * 64
    assert coverage.authored_rs485_map_sha256 is not None
    assert coverage.candidate_group_count == 1


def test_common_references_and_unshared_native_pairs_are_controls() -> None:
    _, context, common_source = rs485_peer_reference_fixture()
    common = _evaluate(
        "synthetic-rs485-reference",
        coach(common_source),
        DesignLintPolicy(),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )
    _, split_context, source = rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"}
    )
    split_pins = {"U2.1", "U2.2", "U3.1", "U3.2"}
    mutated_nets = {
        net: tuple(pin for pin in pins if pin not in split_pins)
        for net, pins in source.nets.items()
    }
    for reference in ("U2", "U3"):
        for suffix, number in (("A", "1"), ("B", "2")):
            net = f"OTHER_{reference}_{suffix}"
            mutated_nets[net] = (f"{reference}.{number}",)
    unshared = source.model_copy(update={"nets": mutated_nets})
    unshared_report = _evaluate(
        "synthetic-rs485-reference",
        coach(unshared),
        DesignLintPolicy(),
        rs485_peer_reference_context=split_context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )

    assert not _findings(common)
    common_coverage = common.rs485_peer_reference_coverage
    assert common_coverage is not None
    assert common_coverage.entries[0].disposition == "COMMON_REFERENCE"
    assert not _findings(unshared_report)
    unshared_coverage = unshared_report.rs485_peer_reference_coverage
    assert unshared_coverage is not None
    assert unshared_coverage.status == "NO_SHARED_ENDPOINTS"


def test_partial_split_survives_missing_reference_assignment() -> None:
    _, context, source = rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_C"},
        incomplete_references=("U3",),
    )
    report = _evaluate(
        "synthetic-rs485-reference",
        coach(source),
        DesignLintPolicy(),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )

    assert len(_findings(report)) == 1
    coverage = report.rs485_peer_reference_coverage
    assert coverage is not None
    assert coverage.status == "INCOMPLETE"
    assert coverage.entries[0].disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW"
    assert coverage.entries[0].incomplete_references == ("U3",)


def test_source_reference_drift_fails_contract_and_stays_incomplete_for_review() -> None:
    analysis, context, source = rs485_peer_reference_fixture()
    nets = dict(source.nets)
    nets["GND_A"] = tuple(pin for pin in nets["GND_A"] if pin != "U2.5")
    nets["GND_B"] = ("U2.5",)
    drifted_source = source.model_copy(update={"nets": nets})

    exact_checks = {item.id: item for item in rs485_checks(analysis, drifted_source)}
    report = _evaluate(
        "synthetic-rs485-reference-source-drift",
        coach(drifted_source),
        DesignLintPolicy(),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )
    coverage = report.rs485_peer_reference_coverage

    assert exact_checks["rs485/field-bus/endpoint/endpoint-u2/pins"].status == "FAIL"
    assert (
        "U2.5 is assigned to GND_B; expected GND_A"
        in exact_checks["rs485/field-bus/endpoint/endpoint-u2/pins"].detail
    )
    assert not _findings(report)
    assert coverage is not None
    assert coverage.status == "INCOMPLETE"
    assert coverage.entries[0].disposition == "INCOMPLETE"
    assert coverage.entries[0].incomplete_references == ("U2",)


def test_absent_map_dnp_and_no_reference_map_remain_visible_without_guessing() -> None:
    _, _, source = rs485_peer_reference_fixture()
    absent = _evaluate(
        "synthetic-rs485-reference",
        coach(source),
        DesignLintPolicy(),
        rs485_peer_reference_context=Rs485PeerReferenceContext(state="not_configured"),
    )
    _, dnp_context, dnp_source = rs485_peer_reference_fixture(dnp=("U3",))
    dnp = _evaluate(
        "synthetic-rs485-reference",
        coach(dnp_source),
        DesignLintPolicy(),
        rs485_peer_reference_context=dnp_context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )
    analysis, context, mapped_source = rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_C"}
    )
    endpoints = tuple(
        endpoint.model_copy(
            update={"pins": tuple(pin for pin in endpoint.pins if pin.role != "reference")}
        )
        if endpoint.reference == "U3"
        else endpoint
        for endpoint in analysis.buses[0].endpoints
    )
    bus = analysis.buses[0].model_copy(update={"endpoints": endpoints})
    no_reference_map = analysis.model_copy(update={"buses": (bus,)})
    no_reference_context = replace(context, analysis=no_reference_map)
    no_reference = _evaluate(
        "synthetic-rs485-reference",
        coach(mapped_source),
        DesignLintPolicy(),
        rs485_peer_reference_context=no_reference_context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )

    assert not _findings(absent)
    absent_coverage = absent.rs485_peer_reference_coverage
    assert absent_coverage is not None
    assert absent_coverage.status == "NOT_CONFIGURED"
    assert not _findings(dnp)
    dnp_coverage = dnp.rs485_peer_reference_coverage
    assert dnp_coverage is not None
    assert dnp_coverage.recognized_endpoint_count == 2
    assert len(_findings(no_reference)) == 1
    no_reference_coverage = no_reference.rs485_peer_reference_coverage
    assert no_reference_coverage is not None
    assert no_reference_coverage.entries[0].incomplete_references == ("U3",)


def test_exact_component_peer_duplicate_suppression_and_review_policy() -> None:
    _, context, source = rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"}
    )
    scan = scan_rs485_peer_references(context, source)
    exact_assignments = {
        pin.pin: (pin.net,)
        for endpoint in scan.reviews[0].endpoints
        for pin in endpoint.reference_pins
        if pin.net is not None
    }
    covering = Candidate(
        rule_id="component.peer_power_pin_assignment_divergence",
        subject="synthetic component peer coverage",
        message="synthetic complete coverage",
        evidence={"peer_role": ("ground/return",), **exact_assignments},
    )
    partial = Candidate(
        rule_id="component.peer_power_pin_assignment_divergence",
        subject="synthetic partial coverage",
        message="synthetic partial coverage",
        evidence={
            "peer_role": ("ground/return",),
            next(iter(exact_assignments)): next(iter(exact_assignments.values())),
        },
    )
    baseline = _evaluate(
        "synthetic-rs485-reference",
        coach(source),
        DesignLintPolicy(),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )
    finding = _findings(baseline)[0]
    blocked = _evaluate(
        "synthetic-rs485-reference",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic blocking policy regression",
                ),
            )
        ),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )
    disabled = _evaluate(
        "synthetic-rs485-reference",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic isolated-link control",
                ),
            )
        ),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )
    ignored = _evaluate(
        "synthetic-rs485-reference",
        coach(source),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic map explicitly documents intentional isolation",
                ),
            )
        ),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )

    assert not rs485_peer_reference_candidates(scan, (covering,))
    assert len(rs485_peer_reference_candidates(scan, (partial,))) == 1
    assert blocked.status == "FAIL"
    assert _findings(blocked)[0].mode == "block"
    disabled_coverage = disabled.rs485_peer_reference_coverage
    assert disabled_coverage is not None
    assert disabled_coverage.mode == "off"
    assert _findings(disabled)[0].disposition == "RULE_OFF"
    assert _findings(ignored)[0].disposition == "IGNORED"


def test_source_and_mapping_order_preserve_the_candidate_fingerprint() -> None:
    _, context, source = rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"}
    )
    baseline = _evaluate(
        "synthetic-rs485-reference",
        coach(source),
        DesignLintPolicy(),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
        }
    )
    reordered_report = _evaluate(
        "synthetic-rs485-reference",
        coach(reordered),
        DesignLintPolicy(),
        rs485_peer_reference_context=context,
        electrical_contract_source_identity=_CURRENT_ELECTRICAL_SOURCE,
    )

    assert _findings(reordered_report)[0].fingerprint == _findings(baseline)[0].fingerprint
    assert _findings(reordered_report)[0].evidence == _findings(baseline)[0].evidence


def test_native_fault_and_control_maps_differ_only_at_the_j3_reference() -> None:
    control = Rs485Analysis.model_validate_json(
        (NATIVE_FIXTURES / "reference-control.json").read_text(encoding="utf-8")
    )
    fault = Rs485Analysis.model_validate_json(
        (NATIVE_FIXTURES / "reference-fault.json").read_text(encoding="utf-8")
    )
    control_pins = {
        pin.pin: pin.net for endpoint in control.buses[0].endpoints for pin in endpoint.pins
    }
    fault_pins = {
        pin.pin: pin.net for endpoint in fault.buses[0].endpoints for pin in endpoint.pins
    }
    differences = {
        pin: (control_pins[pin], fault_pins[pin])
        for pin in control_pins.keys() | fault_pins.keys()
        if control_pins.get(pin) != fault_pins.get(pin)
    }

    assert differences == {"J3.3": ("GND_A", "GND_B")}
    assert control.buses[0].pairs[0].line_1_net == fault.buses[0].pairs[0].line_1_net
    assert control.buses[0].pairs[0].line_2_net == fault.buses[0].pairs[0].line_2_net
