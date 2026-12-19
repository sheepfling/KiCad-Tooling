"""Review mapped zero-volt returns on negative native rail labels."""

import dataclasses

import pytest

from kicad_tooling.hwrepo.connector_mapped_return_voltage import mapped_return_voltage_mismatches
from kicad_tooling.hwrepo.design_lint_mapped_return_voltage import mapped_return_voltage_candidates
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

RULE = "connector.mapped_return_negative_voltage"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def voltage_case(net: str, domain: str):
    observed = signal_sharing_netlist(first_net=net, second_net="OTHER")
    coverage = signal_sharing_coverage(
        observed, roles=("return", "signal"), voltage_domains=(domain, "unknown")
    )
    return observed, coverage


@pytest.mark.parametrize("domain", ("GND", "0V"))
def test_negative_rail_on_zero_reference_requests_review(domain: str) -> None:
    observed, coverage = voltage_case("-5V", domain)
    report, _ = signal_sharing_report(observed, coverage=coverage)
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["component_pin"] == ("J1.1",)
    assert finding.evidence["net_label_volts"] == ("-5",)


@pytest.mark.parametrize(
    ("net", "domain"),
    (
        ("GND", "0V"),
        ("+5V", "GND"),
        ("-5V", "isolated-return"),
        ("RAIL", "GND"),
    ),
)
def test_unresolved_or_matching_returns_are_controls(net: str, domain: str) -> None:
    observed, coverage = voltage_case(net, domain)
    assert not mapped_return_voltage_mismatches(observed, coverage)


def test_return_voltage_evidence_is_bound() -> None:
    observed, coverage = voltage_case("-5V", "GND")
    assert not mapped_return_voltage_mismatches(observed, None)
    assert not mapped_return_voltage_mismatches(
        observed, coverage.model_copy(update={"status": "INCOMPLETE"})
    )
    assert not mapped_return_voltage_mismatches(
        observed.model_copy(update={"dnp_components": ("J1",)}), coverage
    )
    candidate = mapped_return_voltage_candidates(observed, coverage)[0]
    with pytest.raises(ValueError, match="must match current source"):
        dataclasses.replace(candidate, subject="unrelated")
