"""Review explicit project supply-domain labels against native net labels."""

import dataclasses
from decimal import Decimal

import pytest

from kicad_tooling.hwrepo.connector_mapped_voltage_labels import mapped_voltage_label_mismatches
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_mapped_voltage_labels import (
    MappedVoltageLabelCandidate,
    mapped_voltage_label_candidates,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

RULE = "connector.mapped_supply_voltage_label_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def voltage_case(net: str, domain: str):
    observed = signal_sharing_netlist(first_net=net, second_net="OTHER")
    coverage = signal_sharing_coverage(
        observed, roles=("supply", "signal"), voltage_domains=(domain, "unknown")
    )
    return observed, coverage


def test_mapped_supply_voltage_mismatch_requests_review() -> None:
    observed, coverage = voltage_case("+5V", "3V3")
    report, _ = signal_sharing_report(observed, coverage=coverage)
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["component_pin"] == ("J1.1",)
    assert finding.evidence["domain_label_volts"] == ("3.3",)
    assert finding.evidence["net_label_volts"] == ("5",)
    assert finding.evidence["interface_catalog_sha256"] == ("c" * 64,)


@pytest.mark.parametrize(
    ("net", "domain"),
    (("+3.3V", "3V3"), ("RAIL", "3V3"), ("+5V", "external-5v"), ("GND", "VCC")),
)
def test_matching_or_unresolved_labels_are_controls(net: str, domain: str) -> None:
    observed, coverage = voltage_case(net, domain)
    assert not mapped_voltage_label_mismatches(observed, coverage)


def test_stale_incomplete_and_unfitted_maps_are_controls() -> None:
    observed, coverage = voltage_case("+5V", "3V3")
    assert not mapped_voltage_label_mismatches(observed, None)
    assert not mapped_voltage_label_mismatches(
        observed, coverage.model_copy(update={"status": "INCOMPLETE"})
    )
    assert not mapped_voltage_label_mismatches(
        observed.model_copy(update={"dnp_components": ("J1",)}), coverage
    )
    stale = observed.model_copy(update={"nets": {"OTHER": ("J1.1", "J1.2")}})
    assert not mapped_voltage_label_mismatches(stale, coverage)


def test_mapped_voltage_label_source_is_bound() -> None:
    observed, coverage = voltage_case("+5V", "3V3")
    candidate = mapped_voltage_label_candidates(observed, coverage)[0]
    with pytest.raises(ValueError, match="must match current source"):
        dataclasses.replace(candidate, subject="unrelated")


def test_mapped_voltage_label_policy_is_explicit() -> None:
    observed, coverage = voltage_case("+5V", "3V3")
    report, _ = signal_sharing_report(observed, coverage=coverage)
    finding = next(item for item in report.findings if item.rule_id == RULE)
    for policy, expected in (
        (
            DesignLintPolicy(
                rules=(
                    DesignLintRuleOverride(
                        rule_id=RULE, mode="block", reason="Reviewed synthetic requirement"
                    ),
                )
            ),
            "block",
        ),
        (
            DesignLintPolicy(
                rules=(
                    DesignLintRuleOverride(
                        rule_id=RULE, mode="off", reason="Not applicable to this project"
                    ),
                )
            ),
            "off",
        ),
        (
            DesignLintPolicy(
                ignores=(
                    DesignLintIgnore(
                        rule_id=RULE,
                        fingerprint=finding.fingerprint,
                        reason="Reviewed synthetic exception",
                    ),
                )
            ),
            "ignored",
        ),
    ):
        result, _ = signal_sharing_report(observed, coverage=coverage, policy=policy)
        current = next(item for item in result.findings if item.rule_id == RULE)
        if expected == "ignored":
            assert current.disposition == "IGNORED"
        else:
            assert current.mode == expected


def test_mapped_voltage_candidates_share_a_source_snapshot() -> None:
    observed = signal_sharing_netlist(first_net="+5V", second_net="+12V")
    coverage = signal_sharing_coverage(
        observed, roles=("supply", "supply"), voltage_domains=("3V3", "3V3")
    )
    candidates = mapped_voltage_label_candidates(observed, coverage)
    assert len(candidates) == 2
    first, second = candidates
    assert isinstance(first, MappedVoltageLabelCandidate)
    assert isinstance(second, MappedVoltageLabelCandidate)
    assert first.scan is second.scan
    assert first.scan.observed is not observed
    assert first.scan.coverage is not coverage
    with pytest.raises(ValueError, match="must match current source"):
        dataclasses.replace(
            first, source=dataclasses.replace(first.source, net_voltage=Decimal(99))
        )
