"""Review named connector return contacts in one mapped domain on split nets."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]
RULE_ID = "connector.mapped_return_contacts_split_nets"


def _source(*, common: bool = False) -> NetlistContract:
    return signal_sharing_netlist(
        first_net="RETURN_A",
        second_net="RETURN_A" if common else "RETURN_B",
        first_function="RETURN_A",
        second_function="RETURN_B",
    )


def _coverage(source: NetlistContract) -> ConnectorCoverageReport:
    return signal_sharing_coverage(
        source, roles=("return", "return"), voltage_domains=("signal-return", "signal-return")
    )


def _findings(
    source: NetlistContract,
    coverage: ConnectorCoverageReport,
    policy: DesignLintPolicy | None = None,
) -> tuple[DesignLintFinding, ...]:
    report, _ = signal_sharing_report(source, coverage=coverage, policy=policy)
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_mapped_return_split_requests_review():
    source = _source()
    coverage = _coverage(source)
    assert coverage.status == "COMPLETE"
    findings = _findings(source, coverage)
    assert len(findings) == 1
    assert findings[0].evidence["component_pin"] == ("J1.1", "J1.2")
    assert findings[0].evidence["assigned_nets"] == ("RETURN_A", "RETURN_B")
    assert findings[0].evidence["reviewed_voltage_domain"] == ("signal-return",)
    assert "does not require direct connection" in findings[0].message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_generic_and_unmapped_controls_are_quiet():
    common = _source(common=True)
    generic = signal_sharing_netlist(first_net="RETURN_A", second_net="RETURN_B")
    source = _source()
    assert not _findings(common, _coverage(common))
    assert not _findings(generic, _coverage(generic))
    assert not _findings(source, signal_sharing_coverage(source))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_stale_incomplete_dnp_and_reasoned_open_are_quiet():
    source = _source()
    coverage = _coverage(source)
    stale = source.model_copy(update={"pin_functions": {"J1.1": "RETURN_C", "J1.2": "RETURN_B"}})
    dnp = source.model_copy(update={"dnp_components": ("J1",)})
    assert not _findings(stale, coverage)
    assert not _findings(source, coverage.model_copy(update={"status": "INCOMPLETE"}))
    assert not _findings(source, coverage.model_copy(update={"interface_catalog_sha256": None}))
    assert not _findings(dnp, _coverage(dnp))
    reasoned = signal_sharing_coverage(
        source,
        roles=("return", "return"),
        voltage_domains=("signal-return", "signal-return"),
        unconnected_pin_reasons={"1": "Synthetic control"},
    )
    assert not _findings(source, reasoned)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_policy_and_exact_ignore():
    source = _source()
    coverage = _coverage(source)
    baseline = _findings(source, coverage)[0]
    blocked = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID, mode="block", reason="Reviewed synthetic requirement"
            ),
        )
    )
    ignored = DesignLintPolicy(
        ignores=(
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=baseline.fingerprint,
                reason="Intentional synthetic split",
            ),
        )
    )
    assert signal_sharing_report(source, coverage=coverage, policy=blocked)[0].status == "FAIL"
    assert _findings(source, coverage, ignored)[0].disposition == "IGNORED"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_net_order_is_stable():
    source = _source()
    reordered = source.model_copy(update={"nets": dict(reversed(tuple(source.nets.items())))})
    assert _findings(source, _coverage(source)) == _findings(reordered, _coverage(reordered))
