"""Review mapped shield and return contacts on a shared unclassified net."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_mapped_shield_return_sharing import (
    mapped_shield_return_shared_net_candidates,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

RULE = "connector.mapped_shield_return_share_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def coverage(source):
    return signal_sharing_coverage(
        source, signal_names=("CABLE_SHIELD", "RETURN"), roles=("shield", "return")
    )


def test_shared_net_requests_review():
    source = signal_sharing_netlist()
    report, _ = signal_sharing_report(source, coverage=coverage(source))
    (finding,) = [item for item in report.findings if item.rule_id == RULE]
    assert finding.mode == "review"
    assert finding.evidence["return_component_pin"] == ("J1.2",)
    assert finding.evidence["shield_component_pin"] == ("J1.1",)


def test_controls():
    source = signal_sharing_netlist()
    current = coverage(source)
    check = mapped_shield_return_shared_net_candidates
    separate = signal_sharing_netlist(first_net="A", second_net="B")
    dnp = signal_sharing_netlist(dnp=("J1",))
    stale = source.model_copy(update={"pin_functions": {"J1.1": "CHANGED", "J1.2": "Pin_2"}})
    ambiguous = source.model_copy(update={"nets": {**source.nets, "OTHER": ("J1.1",)}})
    assert not check(separate, coverage(separate))
    assert not check(dnp, coverage(dnp))
    assert not check(stale, current)
    assert not check(ambiguous, coverage(ambiguous))
    assert not check(source, current.model_copy(update={"status": "INCOMPLETE"}))
    assert not check(source, current.model_copy(update={"interface_catalog_sha256": None}))
    assert not check(source, signal_sharing_coverage(source, roles=("shield", "signal")))
    for net in ("GND", "+5V"):
        named = signal_sharing_netlist(first_net=net, second_net=net)
        assert not check(named, coverage(named))


def test_policy_and_source_evidence():
    source = signal_sharing_netlist()
    current = coverage(source)
    (candidate,) = mapped_shield_return_shared_net_candidates(source, current)
    with pytest.raises(ValueError):
        replace(candidate, evidence={})
    with pytest.raises(ValueError):
        replace(candidate.source_evidence, returns=())
    report, _ = signal_sharing_report(source, coverage=current)
    (finding,) = [item for item in report.findings if item.rule_id == RULE]
    for mode in ("block", "off", "ignore"):
        policy = (
            DesignLintPolicy(
                ignores=(
                    DesignLintIgnore(
                        rule_id=RULE, fingerprint=finding.fingerprint, reason="Synthetic tie"
                    ),
                )
            )
            if mode == "ignore"
            else DesignLintPolicy(
                rules=(DesignLintRuleOverride(rule_id=RULE, mode=mode, reason="Synthetic policy"),)
            )
        )
        result, _ = signal_sharing_report(source, coverage=current, policy=policy)
        (actual,) = [item for item in result.findings if item.rule_id == RULE]
        if mode == "block":
            assert actual.mode == "block" and result.status == "FAIL"
        else:
            assert actual.disposition == {"off": "RULE_OFF", "ignore": "IGNORED"}[mode]


def test_order_does_not_change_evidence():
    source = signal_sharing_netlist()
    reordered = source.model_copy(update={"nets": dict(reversed(tuple(source.nets.items())))})
    assert mapped_shield_return_shared_net_candidates(source, coverage(source)) == (
        mapped_shield_return_shared_net_candidates(reordered, coverage(reordered))
    )
