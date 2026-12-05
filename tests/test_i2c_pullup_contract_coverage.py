"""I2C pull-up contract coverage prompt regressions."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import candidates, evaluate
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.i2c_pullup_contract import i2c_pullup_checks
from kicad_tooling.hwrepo.i2c_pullup_contract_coverage import (
    i2c_pullup_contract_coverage_candidates,
)
from kicad_tooling.hwrepo.i2c_pullup_heuristics import i2c_pullup_heuristic_coverage
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupAnalysis
from tests.electrical_i2c_support import (
    i2c_connector_series_pullup_netlist,
    i2c_pullup_requirement,
    i2c_series_pullup_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.i2c_pullup_contract_coverage"
NETLIST_SHA256 = "a" * 64
CONTRACT_PATH = "projects/synthetic-i2c/electrical.json"
CONTRACT_SHA256 = "b" * 64


def _coverage(
    state: str = "not_configured",
    spec: I2cPullupAnalysis | None = None,
    *,
    observed=None,
):
    netlist = observed or i2c_series_pullup_netlist()
    has_source = state != "not_configured"
    return i2c_pullup_heuristic_coverage(
        netlist,
        netlist_sha256=NETLIST_SHA256,
        source_path=CONTRACT_PATH if has_source else None,
        source_sha256=CONTRACT_SHA256 if has_source else None,
        state=state,
        spec=spec,
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_visible_sda_scl_pullups_prompt_for_missing_exact_requirement() -> None:
    observed = i2c_series_pullup_netlist()
    coverage = _coverage(observed=observed)

    findings = tuple(
        item
        for item in candidates(observed, i2c_pullup_heuristic_coverage=coverage)
        if item.rule_id == RULE_ID
    )

    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == ("SDA I2C_SDA / SCL I2C_SCL: pull-up requirement coverage")
    assert finding.evidence["ordered_bus_nets"] == ("SDA=I2C_SDA", "SCL=I2C_SCL")
    assert finding.evidence["visible_pullup_lines"] == (
        "SDA=I2C_SDA",
        "SCL=I2C_SCL",
    )
    assert finding.evidence["visible_pullup_paths"] == (
        "R10 + R11=4700Ω to +3V3",
        "R12=4700Ω to +3V3",
    )
    assert finding.evidence["endpoint_pins"] == ("U1.1", "U1.2")
    assert finding.evidence["electrical_requirements_status"] == ("NOT_CONFIGURED",)
    assert finding.evidence["electrical_requirements_path"] == ("not-configured",)
    assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
    assert "does not establish voltage compatibility" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_connector_only_visible_pullups_prompt_for_missing_exact_requirement() -> None:
    observed = i2c_connector_series_pullup_netlist()
    coverage = _coverage(observed=observed)

    findings = i2c_pullup_contract_coverage_candidates(observed, coverage)

    assert len(coverage.connector_entries) == 1
    assert coverage.connector_entries[0].endpoint_pins == ("J1.1", "J1.2")
    assert coverage.connector_entries[0].bus_id is None
    assert coverage.voltage_entries == ()
    assert len(findings) == 1
    assert findings[0].evidence["ordered_bus_nets"] == ("SDA=I2C_SDA", "SCL=I2C_SCL")
    assert findings[0].evidence["endpoint_pins"] == ("J1.1", "J1.2")
    assert findings[0].evidence["visible_pullup_paths"] == (
        "R10 + R11=4700Ω to +3V3",
        "R12=4700Ω to +3V3",
    )
    assert findings[0].evidence["native_netlist_sha256"] == (NETLIST_SHA256,)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_connector_bus_requirement_suppresses_only_coverage_prompt() -> None:
    observed = i2c_connector_series_pullup_netlist()
    requirement = i2c_pullup_requirement()
    coverage = _coverage("required", requirement, observed=observed)

    assert coverage.connector_entries[0].bus_id == "control"
    assert not i2c_pullup_contract_coverage_candidates(observed, coverage)
    checks = {item.id: item for item in i2c_pullup_checks(requirement, observed)}
    assert checks["i2c-pullup/control/sda"].status == "FAIL"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_controller_and_connector_on_one_pair_do_not_duplicate_prompt() -> None:
    observed = i2c_connector_series_pullup_netlist(include_controller=True)
    coverage = _coverage(observed=observed)

    assert coverage.connector_entries == ()
    findings = i2c_pullup_contract_coverage_candidates(observed, coverage)
    assert len(findings) == 1
    assert findings[0].evidence["endpoint_pins"] == ("U1.1", "U1.2")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_connector_without_complete_pin_metadata_is_not_inferred() -> None:
    observed = i2c_connector_series_pullup_netlist().model_copy(update={"pin_electrical_types": {}})
    coverage = _coverage(observed=observed)

    assert coverage.connector_entries == ()
    assert not i2c_pullup_contract_coverage_candidates(observed, coverage)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_ordered_bus_requirement_suppresses_only_coverage_prompt() -> None:
    observed = i2c_series_pullup_netlist()
    coverage = _coverage("required", i2c_pullup_requirement(), observed=observed)

    findings = tuple(
        item
        for item in candidates(observed, i2c_pullup_heuristic_coverage=coverage)
        if item.rule_id == RULE_ID
    )

    assert not findings
    # The rule only asks whether the exact bus was authored; the separate
    # comparison owns path/value correctness.
    assert coverage.status == "COMPLETE"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_requirement_for_a_different_bus_does_not_cover_observed_pair() -> None:
    observed = i2c_series_pullup_netlist()
    base_bus = i2c_pullup_requirement().buses[0]
    unrelated_bus = base_bus.model_copy(
        update={
            "sda": base_bus.sda.model_copy(update={"net": "OTHER_SDA"}),
            "scl": base_bus.scl.model_copy(update={"net": "OTHER_SCL"}),
        }
    )
    spec = I2cPullupAnalysis(basis="Synthetic unrelated bus", buses=(unrelated_bus,))
    coverage = _coverage("required", spec, observed=observed)

    findings = i2c_pullup_contract_coverage_candidates(observed, coverage)

    assert len(findings) == 1
    assert findings[0].evidence["electrical_requirements_path"] == (CONTRACT_PATH,)
    assert findings[0].evidence["electrical_requirements_sha256"] == (CONTRACT_SHA256,)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_pending_contract_prompts_and_explicit_not_applicable_suppresses() -> None:
    observed = i2c_series_pullup_netlist()
    pending = _coverage("pending", observed=observed)
    not_applicable = _coverage("not_applicable", observed=observed)

    assert len(i2c_pullup_contract_coverage_candidates(observed, pending)) == 1
    assert not i2c_pullup_contract_coverage_candidates(observed, not_applicable)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_no_visible_local_pullup_does_not_duplicate_missing_path_prompt() -> None:
    observed = i2c_series_pullup_netlist(dnp=("R10", "R11", "R12"))
    coverage = _coverage(observed=observed)

    assert not i2c_pullup_contract_coverage_candidates(observed, coverage)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_fingerprint_is_stable_under_unrelated_netlist_reordering() -> None:
    for observed in (i2c_series_pullup_netlist(), i2c_connector_series_pullup_netlist()):
        reordered = observed.model_copy(
            update={
                "nets": dict(reversed(tuple(observed.nets.items()))),
                "components": dict(reversed(tuple(observed.components.items()))),
            }
        )
        first = i2c_pullup_contract_coverage_candidates(observed, _coverage(observed=observed))
        second = i2c_pullup_contract_coverage_candidates(reordered, _coverage(observed=reordered))

        assert tuple(map(fingerprint, first)) == tuple(map(fingerprint, second))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_policy_can_turn_off_or_block_configuration_prompt() -> None:
    observed = i2c_series_pullup_netlist()
    coverage = _coverage(observed=observed)
    # The public evaluator applies normal project overrides to the new rule.
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-i2c",
        observed=observed,
        netlist_sha256=NETLIST_SHA256,
    )
    for mode, disposition in (("off", "RULE_OFF"), ("block", "OPEN")):
        report = evaluate(
            "synthetic-i2c",
            coach,
            DesignLintPolicy(
                rules=(
                    DesignLintRuleOverride(
                        rule_id=RULE_ID,
                        mode=mode,
                        reason=f"Synthetic project selects {mode}",
                    ),
                )
            ),
            i2c_pullup_heuristic_coverage=coverage,
        )
        finding = next(item for item in report.findings if item.rule_id == RULE_ID)
        assert finding.disposition == disposition
        assert finding.mode == mode
        assert report.status == ("FAIL" if mode == "block" else "REVIEW")
