"""Review explicit mapped supply and return roles on a shared native net."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_mapped_power_return_sharing import (
    mapped_supply_return_shared_net_candidates,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="connector.mapped_supply_return_share_net"),
]
RULE = "connector.mapped_supply_return_share_net"


def coverage(source):
    return signal_sharing_coverage(
        source, signal_names=("SUPPLY", "RETURN"), roles=("supply", "return")
    )


def test_shared_net_requests_review():
    source = signal_sharing_netlist()
    report, _ = signal_sharing_report(source, coverage=coverage(source))
    (finding,) = [item for item in report.findings if item.rule_id == RULE]
    assert finding.evidence["supply_component_pin"] == ("J1.1",)
    assert finding.evidence["return_component_pin"] == ("J1.2",)
    assert finding.disposition == "OPEN"
    assert finding.mode == "review"


def test_separate_and_ineligible_contacts_are_quiet():
    source = signal_sharing_netlist()
    current = coverage(source)
    stale = source.model_copy(update={"pin_functions": {"J1.1": "CHANGED", "J1.2": "Pin_2"}})
    ambiguous = source.model_copy(update={"nets": {**source.nets, "OTHER": ("J1.1",)}})
    dnp = signal_sharing_netlist(dnp=("J1",))
    separate = signal_sharing_netlist(first_net="A", second_net="B")
    check = mapped_supply_return_shared_net_candidates
    assert not check(separate, coverage(separate))
    assert not check(stale, current)
    assert not check(ambiguous, coverage(ambiguous))
    assert not check(dnp, coverage(dnp))
    assert not check(source, current.model_copy(update={"status": "INCOMPLETE"}))
    assert not check(source, current.model_copy(update={"interface_catalog_sha256": None}))
    assert not check(source, signal_sharing_coverage(source, roles=("signal", "return")))


def test_policy_and_source_evidence():
    source = signal_sharing_netlist()
    current = coverage(source)
    (candidate,) = mapped_supply_return_shared_net_candidates(source, current)
    with pytest.raises(ValueError):
        replace(candidate, evidence={})
    baseline, _ = signal_sharing_report(source, coverage=current)
    (finding,) = [item for item in baseline.findings if item.rule_id == RULE]
    for mode, disposition in (("block", "BLOCK"), ("off", "RULE_OFF")):
        policy = DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE, mode=mode, reason="Synthetic policy"),)
        )
        report, _ = signal_sharing_report(source, coverage=current, policy=policy)
        (actual,) = [item for item in report.findings if item.rule_id == RULE]
        assert (actual.mode if mode == "block" else actual.disposition) == (
            "block" if mode == "block" else disposition
        )
        if mode == "block":
            assert report.status == "FAIL"
    policy = DesignLintPolicy(
        ignores=(
            DesignLintIgnore(
                rule_id=RULE, fingerprint=finding.fingerprint, reason="Synthetic disposition"
            ),
        )
    )
    report, _ = signal_sharing_report(source, coverage=current, policy=policy)
    assert any(item.rule_id == RULE and item.disposition == "IGNORED" for item in report.findings)


def test_order_does_not_change_evidence():
    source = signal_sharing_netlist()
    reordered = source.model_copy(update={"nets": dict(reversed(tuple(source.nets.items())))})
    check = mapped_supply_return_shared_net_candidates
    assert check(source, coverage(source)) == check(reordered, coverage(reordered))


@pytest.mark.parametrize("net", ("GND", "+5V"))
def test_recognized_rail_labels_are_owned_by_existing_checks(net):
    source = signal_sharing_netlist(first_net=net, second_net=net)
    assert not mapped_supply_return_shared_net_candidates(source, coverage(source))


def test_source_evidence_rejects_omitted_and_duplicate_contacts():
    source = signal_sharing_netlist()
    (candidate,) = mapped_supply_return_shared_net_candidates(source, coverage(source))
    evidence = candidate.source_evidence
    with pytest.raises(ValueError):
        replace(evidence, supplies=())
    with pytest.raises(ValueError):
        replace(evidence, returns=evidence.returns * 2)
