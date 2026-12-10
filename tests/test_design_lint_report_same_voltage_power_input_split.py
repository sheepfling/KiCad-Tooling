"""Reports retain native pin functions for same-voltage supply-split reviews."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.component_peer_pin_support import lint_report
from tests.design_lint_fixtures.same_voltage_power_inputs import (
    RULE_ID,
    same_voltage_power_input_netlist,
    same_voltage_power_input_review_policy,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _report(*, functions: dict[str, str] | None = None) -> DesignLintReport:
    return lint_report(
        same_voltage_power_input_netlist(functions=functions),
        same_voltage_power_input_review_policy(),
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_schema_34_retains_native_pin_functions_and_round_trips() -> None:
    report = _report()
    assert report.schema_version == "60"
    assert report.same_voltage_power_input_sources is not None
    assert len(report.same_voltage_power_input_sources) == 1
    source = report.same_voltage_power_input_sources[0]
    assert source.reference == "U1"
    assert source.symbol == "Lint:MultiSupplyIC"
    assert source.nominal_voltage == "3.3"
    assert source.netlist_sha256 == report.netlist_sha256
    assert tuple(
        (item.pin, item.native_function, item.function_key, item.net) for item in source.assignments
    ) == (
        ("U1.1", "VDD", "vdd", "+3V3"),
        ("U1.2", "VDDIO", "vddio", "3.3V"),
    )
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.evidence["native_pin_functions"] == ("U1.1=VDD", "U1.2=VDDIO")
    assert finding.evidence["recognized_power_function_keys"] == (
        "U1.1=vdd",
        "U1.2=vddio",
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_report_rejects_changed_native_function_source() -> None:
    payload = json.loads(_report().model_dump_json())
    payload["same_voltage_power_input_sources"][0]["assignments"][1]["native_function"] = "VCC"
    payload["same_voltage_power_input_sources"][0]["assignments"][1]["function_key"] = "vcc"

    with pytest.raises(
        ValueError,
        match="Same-voltage power-input findings must match retained source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_current_schema_requires_source_rows_and_schema_32_remains_readable() -> None:
    payload = json.loads(_report().model_dump_json())
    del payload["same_voltage_power_input_sources"]

    with pytest.raises(
        ValueError,
        match="Design-lint schema v33 requires same-voltage power-input sources",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload["schema_version"] = "32"
    payload.pop("protocol_candidate_source_scan", None)
    legacy = DesignLintReport.model_validate_json(json.dumps(payload))
    assert legacy.schema_version == "32"
    assert legacy.same_voltage_power_input_sources is None


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_fingerprint_distinguishes_native_supply_function_changes() -> None:
    baseline = _report()
    changed = _report(functions={"U1.1": "VDD", "U1.2": "VCC"})
    baseline_finding = next(item for item in baseline.findings if item.rule_id == RULE_ID)
    changed_finding = next(item for item in changed.findings if item.rule_id == RULE_ID)

    assert baseline_finding.fingerprint != changed_finding.fingerprint
