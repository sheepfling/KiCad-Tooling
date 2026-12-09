"""Review split explicit references across Ethernet management peers."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import candidates, evaluate
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ethernet_management_peers import ethernet_management_peer_netlist

RULE_ID = "bus.ethernet_management_peer_reference_review"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _findings(source: NetlistContract):
    return tuple(item for item in candidates(source) if item.rule_id == RULE_ID)


def _report(
    source: NetlistContract,
    *,
    mode: str = "review",
    ignore: DesignLintIgnore | None = None,
):
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason="Exercise synthetic Ethernet management peer references.",
            ),
        ),
        ignores=() if ignore is None else (ignore,),
    )
    return evaluate("synthetic-ethernet-management-peers", coach(source), policy)


def test_shared_management_pair_with_split_explicit_references_requests_review() -> None:
    source = ethernet_management_peer_netlist(reference_nets=("GND_A", "GND_B"))

    (finding,) = _findings(source)
    report = _report(source)
    (resolved,) = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert finding.subject == "MDC ETH_MDC / MDIO ETH_MDIO: U1, U2"
    assert finding.evidence == {
        "MDC": ("ETH_MDC",),
        "MDIO": ("ETH_MDIO",),
        "participants": ("U1", "U2"),
        "management_assignments": (
            "U1: U1.1 on ETH_MDC; U1.2 on ETH_MDIO",
            "U2: U2.1 on ETH_MDC; U2.2 on ETH_MDIO",
        ),
        "reference_assignments": (
            "U1: U1.3 on GND_A",
            "U2: U2.3 on GND_B",
        ),
    }
    assert resolved.mode == "review"
    assert resolved.disposition == "OPEN"
    assert "do not prove that return domains must be common" in finding.message


def test_common_reference_and_distinct_management_buses_are_quiet() -> None:
    common = ethernet_management_peer_netlist(reference_nets=("GND", "GND"))
    separate_buses = ethernet_management_peer_netlist(
        clock_nets=("MDC_A", "MDC_B"),
        data_nets=("MDIO_A", "MDIO_B"),
        reference_nets=("GND_A", "GND_B"),
    )

    assert not _findings(common)
    assert not _findings(separate_buses)


def test_incomplete_peer_preserves_known_split_without_guessing_its_return() -> None:
    source = ethernet_management_peer_netlist(
        references=("U1", "U2", "U3"),
        reference_nets=("GND_A", "GND_B", "GND_C"),
        incomplete_reference_metadata=("U3",),
    )

    (finding,) = _findings(source)

    assert finding.evidence["participants"] == ("U1", "U2", "U3")
    assert finding.evidence["unavailable_reference_evidence"] == ("U3",)
    assert finding.evidence["reference_assignments"][-1] == (
        "U3: no supported explicit return-pin assignment"
    )


def test_multiple_explicit_returns_on_one_peer_are_reported_without_collapsing_evidence() -> None:
    base = ethernet_management_peer_netlist(reference_nets=("GND_A", "GND_A"))
    source = base.model_copy(
        update={
            "nets": {
                **base.nets,
                "GND_B": ("U1.5",),
            },
            "component_pin_numbers": {
                **base.component_pin_numbers,
                "U1": ("1", "2", "3", "4", "5"),
            },
            "pin_functions": {**base.pin_functions, "U1.5": "GND"},
            "pin_electrical_types": {**base.pin_electrical_types, "U1.5": "passive"},
        }
    )

    (finding,) = _findings(source)

    assert finding.evidence["reference_assignments"][0] == ("U1: U1.3 on GND_A; U1.5 on GND_B")


def test_dnp_incomplete_inventory_open_and_same_net_signal_pairs_are_controls() -> None:
    split = ethernet_management_peer_netlist(reference_nets=("GND_A", "GND_B"))
    dnp = ethernet_management_peer_netlist(reference_nets=("GND_A", "GND_B"), dnp=("U2",))
    incomplete = ethernet_management_peer_netlist(
        reference_nets=("GND_A", "GND_B"), incomplete_inventory=("U2",)
    )
    open_return = ethernet_management_peer_netlist(reference_nets=("GND_A", None))
    same_management_net = ethernet_management_peer_netlist(
        clock_nets=("ETH_MGMT", "ETH_MGMT"),
        data_nets=("ETH_MGMT", "ETH_MGMT"),
        reference_nets=("GND_A", "GND_B"),
    )

    assert not _findings(dnp)
    assert not _findings(incomplete)
    assert not _findings(open_return)
    assert not _findings(same_management_net)
    assert _findings(split)


def test_component_peer_review_suppresses_the_same_split_reference_evidence() -> None:
    source = ethernet_management_peer_netlist(
        reference_nets=("GND_A", "GND_B"),
        symbols={"U1": "Synthetic:SameMac", "U2": "Synthetic:SameMac"},
    )
    component_findings = tuple(
        item
        for item in candidates(source)
        if item.rule_id == "component.peer_power_pin_assignment_divergence"
    )

    assert component_findings
    from kicad_tooling.hwrepo.ethernet_management_peer_reference import (
        ethernet_management_peer_reference_candidates,
    )

    assert not ethernet_management_peer_reference_candidates(source, component_findings)


def test_project_policy_and_exact_ignore_apply() -> None:
    source = ethernet_management_peer_netlist(reference_nets=("GND_A", "GND_B"))
    baseline = next(item for item in _report(source).findings if item.rule_id == RULE_ID)
    blocked = _report(source, mode="block")
    disabled = _report(source, mode="off")
    ignored = _report(
        source,
        ignore=DesignLintIgnore(
            rule_id=RULE_ID,
            fingerprint=baseline.fingerprint,
            reason="Synthetic project explicitly keeps these reference domains separate.",
        ),
    )

    assert blocked.status == "FAIL"
    assert next(item for item in disabled.findings if item.rule_id == RULE_ID).disposition == (
        "RULE_OFF"
    )
    assert next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == (
        "IGNORED"
    )


def test_mapping_order_and_neutral_net_rename_are_deterministic() -> None:
    source = ethernet_management_peer_netlist(reference_nets=("GND_A", "GND_B"))
    reordered = source.model_copy(
        update={
            "nets": {
                name: tuple(reversed(pins)) for name, pins in reversed(tuple(source.nets.items()))
            },
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
        }
    )
    renamed = source.model_copy(
        update={
            "nets": {
                "MANAGEMENT_CLOCK": source.nets["ETH_MDC"],
                "MANAGEMENT_DATA": source.nets["ETH_MDIO"],
                "RETURN_A": source.nets["GND_A"],
                "RETURN_B": source.nets["GND_B"],
                "+3V3": source.nets["+3V3"],
            }
        }
    )

    (first,) = _findings(source)
    (second,) = _findings(reordered)
    (renamed_finding,) = _findings(renamed)

    assert first == second
    assert first.evidence["participants"] == renamed_finding.evidence["participants"]
    assert (
        first.evidence["reference_assignments"] != renamed_finding.evidence["reference_assignments"]
    )
