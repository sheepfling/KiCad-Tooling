"""Review native voltage functions against source-matched connector domains."""

import dataclasses

import pytest

from kicad_tooling.hwrepo.connector_mapped_function_voltage import (
    mapped_function_voltage_mismatches,
)
from kicad_tooling.hwrepo.design_lint_mapped_function_voltage import (
    MappedFunctionVoltageCandidate,
    mapped_function_voltage_candidates,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

RULE = "connector.mapped_supply_function_voltage_mismatch"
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
        observed, roles=("supply", "signal"), voltage_domains=(domain, "unknown")
    )
    return observed, coverage


def test_mapped_function_voltage_mismatch() -> None:
    observed, coverage = voltage_case("USB_5V", "3V3")
    report, _ = signal_sharing_report(observed, coverage=coverage)
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["native_function"] == ("USB_5V",)
    assert finding.evidence["domain_label_volts"] == ("3.3",)
    assert finding.evidence["function_label_volts"] == ("5",)


@pytest.mark.parametrize("function", ("GND", "0V"))
def test_zero_reference_function_on_mapped_supply_requests_review(function: str) -> None:
    observed, coverage = voltage_case(function, "3V3")
    findings = mapped_function_voltage_mismatches(observed, coverage)
    assert len(findings) == 1
    assert findings[0].function_voltage == 0
    assert findings[0].contact.nets == ("OPAQUE",)


@pytest.mark.parametrize(
    ("function", "domain"),
    (
        ("3.3V", "3V3"),
        ("USB_3V3", "3V3"),
        ("VCC", "3V3"),
        ("USB_5V_SENSE", "3V3"),
        ("5V", "external-3v3"),
    ),
)
def test_mapped_function_voltage_controls(function: str, domain: str) -> None:
    observed, coverage = voltage_case(function, domain)
    assert not mapped_function_voltage_mismatches(observed, coverage)


def test_mapped_function_voltage_source_binding() -> None:
    observed, coverage = voltage_case("5V", "3V3")
    candidate = mapped_function_voltage_candidates(observed, coverage)[0]
    assert isinstance(candidate, MappedFunctionVoltageCandidate)
    with pytest.raises(ValueError, match="must match current source"):
        dataclasses.replace(candidate, subject="unrelated")
    assert not mapped_function_voltage_mismatches(
        observed, coverage.model_copy(update={"status": "INCOMPLETE"})
    )
    assert not mapped_function_voltage_mismatches(
        observed.model_copy(update={"dnp_components": ("J1",)}), coverage
    )
