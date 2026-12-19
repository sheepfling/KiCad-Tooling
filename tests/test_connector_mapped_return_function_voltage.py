"""Review native voltage functions against source-matched connector domains."""

import dataclasses

import pytest

from kicad_tooling.hwrepo.connector_mapped_return_function_voltage import (
    mapped_return_function_voltage_mismatches,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_mapped_return_function_voltage import (
    MappedReturnFunctionVoltageCandidate,
    mapped_return_function_voltage_candidates,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

RULE = "connector.mapped_return_function_voltage_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def voltage_case(function: str, domain: str):
    observed = signal_sharing_netlist(
        first_net="OPAQUE", second_net="OTHER", first_function=function
    )
    observed = observed.model_copy(
        update={
            "components": {"J1": ComponentContract(value="Synthetic", footprint="Synthetic:Port")},
            "complete_symbol_inventories": ("J1",),
        }
    )
    coverage = signal_sharing_coverage(
        observed, roles=("return", "signal"), voltage_domains=(domain, "unknown")
    )
    return observed, coverage


def test_mapped_return_function_voltage_mismatch() -> None:
    observed, coverage = voltage_case("USB_5V", "GND")
    report, _ = signal_sharing_report(observed, coverage=coverage)
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["native_function"] == ("USB_5V",)
    assert finding.evidence["domain_label_volts"] == ("0",)
    assert finding.evidence["function_label_volts"] == ("5",)


@pytest.mark.parametrize(
    ("function", "domain"),
    (
        ("0V", "GND"),
        ("GND", "0V"),
        ("VCC", "GND"),
        ("USB_5V_SENSE", "GND"),
        ("5V", "isolated-return"),
    ),
)
def test_mapped_return_function_voltage_controls(function: str, domain: str) -> None:
    observed, coverage = voltage_case(function, domain)
    assert not mapped_return_function_voltage_mismatches(observed, coverage)


def test_mapped_return_function_voltage_source_binding() -> None:
    observed, coverage = voltage_case("5V", "0V")
    candidate = mapped_return_function_voltage_candidates(observed, coverage)[0]
    assert isinstance(candidate, MappedReturnFunctionVoltageCandidate)
    with pytest.raises(ValueError, match="must match current source"):
        dataclasses.replace(candidate, subject="unrelated")
    assert not mapped_return_function_voltage_mismatches(
        observed, coverage.model_copy(update={"status": "INCOMPLETE"})
    )
    assert not mapped_return_function_voltage_mismatches(
        observed.model_copy(update={"dnp_components": ("J1",)}), coverage
    )


@pytest.mark.parametrize("function", ("-5V", "+5V"))
def test_nonzero_return_function_on_opaque_net(function: str) -> None:
    observed, coverage = voltage_case(function, "0V")
    findings = mapped_return_function_voltage_mismatches(observed, coverage)
    assert len(findings) == 1
    assert findings[0].contact.nets == ("OPAQUE",)


@pytest.mark.parametrize(
    ("mode", "disposition", "status"),
    (("review", "OPEN", "REVIEW"), ("block", "OPEN", "FAIL"), ("off", "RULE_OFF", "REVIEW")),
)
def test_mapped_return_function_voltage_policy(mode, disposition, status) -> None:
    observed, coverage = voltage_case("5V", "GND")
    policy = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE, mode=mode, reason="Synthetic review"),)
    )
    report, _ = signal_sharing_report(observed, coverage=coverage, policy=policy)
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert (finding.mode, finding.disposition, report.status) == (mode, disposition, status)


def test_mapped_return_function_voltage_ignore_expires() -> None:
    observed, coverage = voltage_case("5V", "GND")
    report, _ = signal_sharing_report(observed, coverage=coverage)
    finding = next(item for item in report.findings if item.rule_id == RULE)
    ignore = DesignLintIgnore(
        rule_id=RULE,
        fingerprint=finding.fingerprint,
        reason="Synthetic exception",
        valid_through="2026-12-18",
    )
    for day, disposition in (("2026-12-18", "IGNORED"), ("2026-12-19", "OPEN")):
        policy = DesignLintPolicy(review_date=day, ignores=(ignore,))
        result, _ = signal_sharing_report(observed, coverage=coverage, policy=policy)
        current = next(item for item in result.findings if item.rule_id == RULE)
        assert current.fingerprint == finding.fingerprint
        assert current.disposition == disposition
