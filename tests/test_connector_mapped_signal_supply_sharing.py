"""Review mapped signal and supply contacts on an unclassified net."""

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

RULE_ID = "connector.mapped_signal_supply_share_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _findings(source, *, coverage=None, policy=None):
    if coverage is None:
        coverage = signal_sharing_coverage(
            source, signal_names=("SUPPLY", "UART_RX"), roles=("supply", "signal")
        )
    report, _ = signal_sharing_report(source, coverage=coverage, policy=policy)
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


def test_signal_supply_shared_net_requests_review() -> None:
    (finding,) = _findings(signal_sharing_netlist())
    assert finding.mode == "review"
    assert finding.evidence["supply_component_pin"] == ("J1.1",)
    assert finding.evidence["signal_component_pin"] == ("J1.2",)
    assert finding.evidence["assigned_net"] == ("SHARED_SIGNAL_NET",)


def test_controls() -> None:
    source = signal_sharing_netlist()
    coverage = signal_sharing_coverage(source, roles=("supply", "signal"))
    assert not _findings(signal_sharing_netlist(first_net="SUPPLY", second_net="DATA"))
    assert not _findings(signal_sharing_netlist(dnp=("J1",)))
    assert not _findings(source, coverage=coverage.model_copy(update={"status": "INCOMPLETE"}))
    assert not _findings(
        source, coverage=coverage.model_copy(update={"interface_catalog_sha256": None})
    )
    stale = source.model_copy(update={"pin_functions": {**source.pin_functions, "J1.1": "Pin_9"}})
    assert not _findings(stale, coverage=coverage)
    ambiguous = source.model_copy(update={"nets": {**source.nets, "OTHER": ("J1.1",)}})
    assert not _findings(ambiguous)
    for roles in (("return", "signal"), ("shield", "signal"), ("signal", "signal")):
        assert not _findings(source, coverage=signal_sharing_coverage(source, roles=roles))
    opened = signal_sharing_coverage(
        source, roles=("supply", "signal"), unconnected_pin_reasons={"1": "Synthetic open"}
    )
    assert not _findings(source, coverage=opened)


def test_mapping_order_preserves_result() -> None:
    source = signal_sharing_netlist()
    reordered = source.model_copy(update={"nets": dict(reversed(tuple(source.nets.items())))})
    assert _findings(source) == _findings(reordered)


@pytest.mark.parametrize("mode", ["block", "off", "ignore"])
def test_project_policy(mode: str) -> None:
    source = signal_sharing_netlist()
    (baseline,) = _findings(source)
    policy = (
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID, fingerprint=baseline.fingerprint, reason="Synthetic tie"
                ),
            )
        )
        if mode == "ignore"
        else DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Synthetic policy"),)
        )
    )
    (finding,) = _findings(source, policy=policy)
    assert finding.disposition == {"block": "OPEN", "off": "RULE_OFF", "ignore": "IGNORED"}[mode]
