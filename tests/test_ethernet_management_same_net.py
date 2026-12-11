"""Fault, valid-control, and policy cases for tied Ethernet management pins."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint import candidates, evaluate
from kicad_tooling.hwrepo.design_lint_ethernet_management_same_net_candidate_evidence import (
    EthernetManagementSameNetCandidate,
)
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ethernet_management_labels import ethernet_management_netlist

RULE_ID = "bus.ethernet_management_same_net"
pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


def _rule_findings(source: NetlistContract):
    return tuple(item for item in candidates(source) if item.rule_id == RULE_ID)


def _review(source: NetlistContract, mode: str = "review", ignore: DesignLintIgnore | None = None):
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason="Review synthetic Ethernet management pin assignments",
            ),
        ),
        ignores=() if ignore is None else (ignore,),
    )
    return evaluate("synthetic-ethernet-management-same-net", coach(source), policy)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_same_net_mdc_mdio_requests_review_and_separate_control_is_quiet() -> None:
    fault = ethernet_management_netlist(labels=("ETH_MGMT", "ETH_MGMT"))
    finding = _rule_findings(fault)[0]
    reviewed = next(item for item in _review(fault).findings if item.rule_id == RULE_ID)
    control = ethernet_management_netlist()

    assert finding.subject == "U1: Ethernet MDC/MDIO share ETH_MGMT"
    assert isinstance(finding, EthernetManagementSameNetCandidate)
    assert finding.source_evidence.observed is fault
    assert finding.evidence == {
        "component": ("U1",),
        "clock_pin": ("U1.5",),
        "clock_function": ("MDC",),
        "data_pin": ("U1.6",),
        "data_function": ("MDIO",),
        "net": ("ETH_MGMT",),
    }
    assert reviewed.mode == "review"
    assert reviewed.disposition == "OPEN"
    assert not _rule_findings(control)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_typed_candidate_rejects_changed_assignments_and_driver_types() -> None:
    fault = ethernet_management_netlist(labels=("ETH_MGMT", "ETH_MGMT"))
    candidate = _rule_findings(fault)[0]
    source = candidate.source_evidence

    with pytest.raises(ValueError, match="exact shared assignments"):
        replace(source, observed=fault.model_copy(update={"nets": {"OTHER": ("U1.5", "U1.6")}}))

    output_source = fault.model_copy(
        update={"pin_electrical_types": {"U1.5": "output", "U1.6": "output"}}
    )
    with pytest.raises(ValueError, match="two native output pins"):
        replace(
            source,
            observed=output_source,
            clock_electrical_type="output",
            data_electrical_type="output",
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_dnp_open_ambiguous_duplicate_and_output_pairs_are_not_classified() -> None:
    fault = ethernet_management_netlist(labels=("ETH_MGMT", "ETH_MGMT"))
    open_pin = ethernet_management_netlist(
        labels=("ETH_MGMT", "ETH_MGMT"), open_functions=("MDIO",)
    )
    ambiguous = fault.model_copy(update={"nets": {"ETH_MGMT": ("U1.5", "U1.6"), "AUX": ("U1.5",)}})
    duplicate_role = ethernet_management_netlist(functions=("MDC", "MDC"))
    output_pair = fault.model_copy(
        update={"pin_electrical_types": {"U1.5": "output", "U1.6": "output"}}
    )
    incomplete = fault.model_copy(update={"component_pin_numbers": {"U1": ("5",)}})

    assert not _rule_findings(
        ethernet_management_netlist(labels=("ETH_MGMT", "ETH_MGMT"), dnp=True)
    )
    assert not _rule_findings(open_pin)
    assert not _rule_findings(ambiguous)
    assert not _rule_findings(duplicate_role)
    assert not _rule_findings(output_pair)
    assert not _rule_findings(incomplete)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_policy_can_turn_off_block_or_ignore_the_specific_same_net_candidate() -> None:
    fault = ethernet_management_netlist(labels=("ETH_MGMT", "ETH_MGMT"))
    reviewed = next(item for item in _review(fault).findings if item.rule_id == RULE_ID)
    default = evaluate("synthetic-ethernet-management-same-net", coach(fault), DesignLintPolicy())
    blocked = _review(fault, "block")
    disabled = _review(fault, "off")
    ignored = _review(
        fault,
        ignore=DesignLintIgnore(
            rule_id=RULE_ID,
            fingerprint=reviewed.fingerprint,
            reason="Synthetic management pins intentionally share the net",
        ),
    )

    default_finding = next(item for item in default.findings if item.rule_id == RULE_ID)
    assert default_finding.mode == "review"
    assert blocked.status == "FAIL"
    disabled_finding = next(item for item in disabled.findings if item.rule_id == RULE_ID)
    assert disabled.status == "PASS"
    assert disabled_finding.disposition == "RULE_OFF"
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_reordering_is_stable_and_splitting_the_net_clears_the_finding() -> None:
    fault = ethernet_management_netlist(labels=("ETH_MGMT", "ETH_MGMT"))
    reordered = fault.model_copy(
        update={
            "nets": dict(reversed(tuple(fault.nets.items()))),
            "pin_functions": dict(reversed(tuple(fault.pin_functions.items()))),
        }
    )
    first = _rule_findings(fault)[0]
    second = _rule_findings(reordered)[0]
    reviewed_first = next(item for item in _review(fault).findings if item.rule_id == RULE_ID)
    reviewed_second = next(item for item in _review(reordered).findings if item.rule_id == RULE_ID)

    assert first == second
    assert (reviewed_first.fingerprint, reviewed_first.evidence) == (
        reviewed_second.fingerprint,
        reviewed_second.evidence,
    )
    assert not _rule_findings(ethernet_management_netlist())
