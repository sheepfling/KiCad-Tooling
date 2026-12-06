"""Review fitted IC outputs without an authored source disposition policy."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from kicad_tooling.hwrepo.design_lint_power_output_coverage_review import (
    fitted_ic_power_output_coverage_configuration_candidates,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from tests.power_connectivity_coverage_configuration_support import (
    ELECTRICAL_PATH,
    NATIVE_NETLIST_SHA256,
    power_connectivity_coverage_configuration_from_contract,
)
from tests.power_connectivity_ic_supply_support import (
    ic_power_input_connectivity_requirement,
    ic_supply_connectivity_requirement,
    ic_supply_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]

RULE_ID = "power.ic_power_output_coverage_unconfigured"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_contract_prompts_for_each_fitted_ic_power_output() -> None:
    configuration = PowerConnectivityCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )

    candidates = fitted_ic_power_output_coverage_configuration_candidates(
        ic_supply_netlist(), configuration
    )

    assert tuple(item.subject for item in candidates) == (
        "U40: IC power-output coverage is not configured",
        "U41: IC power-output coverage is not configured",
    )
    assert tuple(item.evidence["native_power_output_pins"] for item in candidates) == (
        ("U40.2",),
        ("U41.2",),
    )
    assert all("does not infer that a pin is a board rail" in item.message for item in candidates)
    assert all(
        item.evidence["native_netlist_sha256"] == (NATIVE_NETLIST_SHA256,) for item in candidates
    )
    assert all(
        item.evidence["electrical_requirements_path"] == ("not-configured",) for item in candidates
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_pending_or_unconfigured_output_coverage_keeps_source_identity(tmp_path: Path) -> None:
    cases: tuple[
        tuple[PowerConnectivityAnalysis | AnalysisPending | None, str, str | None], ...
    ] = (
        (None, "unconfigured", None),
        (
            ic_supply_connectivity_requirement().model_copy(
                update={"component_power_output_coverage": "off"}
            ),
            "required",
            None,
        ),
        (
            AnalysisPending(reason="Synthetic source review is not complete"),
            "pending",
            "Synthetic source review is not complete",
        ),
    )
    for power_connectivity, status, reason in cases:
        configuration = power_connectivity_coverage_configuration_from_contract(
            tmp_path, power_connectivity
        )
        candidates = fitted_ic_power_output_coverage_configuration_candidates(
            ic_supply_netlist(), configuration
        )

        assert configuration.status == status
        assert configuration.electrical_requirements_path == ELECTRICAL_PATH
        assert configuration.electrical_requirements_sha256 is not None
        assert configuration.native_netlist_sha256 == NATIVE_NETLIST_SHA256
        assert len(candidates) == 2
        assert all(
            item.evidence["electrical_requirements_sha256"]
            == (configuration.electrical_requirements_sha256,)
            for item in candidates
        )
        if reason:
            assert all(reason in item.message for item in candidates)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_output_coverage_requirement_suppresses_configuration_prompt(tmp_path: Path) -> None:
    requirement = ic_supply_connectivity_requirement().model_copy(
        update={"component_power_output_coverage": "required"}
    )
    configuration = power_connectivity_coverage_configuration_from_contract(tmp_path, requirement)

    assert configuration.component_power_output_coverage == "required"
    assert not fitted_ic_power_output_coverage_configuration_candidates(
        ic_supply_netlist(), configuration
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_input_coverage_does_not_claim_output_source_dispositions(tmp_path: Path) -> None:
    configuration = power_connectivity_coverage_configuration_from_contract(
        tmp_path, ic_power_input_connectivity_requirement()
    )

    assert configuration.status == "required"
    assert configuration.component_power_output_coverage == "off"
    assert tuple(
        item.evidence["reference"]
        for item in fitted_ic_power_output_coverage_configuration_candidates(
            ic_supply_netlist(), configuration
        )
    ) == (("U40",), ("U41",))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_not_applicable_and_dnp_controls_are_quiet_for_their_scope(tmp_path: Path) -> None:
    not_applicable = power_connectivity_coverage_configuration_from_contract(
        tmp_path,
        AnalysisNotApplicable(
            reason="Synthetic board has no IC output coverage scope", mode="not_applicable"
        ),
    )
    assert not fitted_ic_power_output_coverage_configuration_candidates(
        ic_supply_netlist(), not_applicable
    )

    observed = ic_supply_netlist().model_copy(update={"dnp_components": ("U40",)})
    missing = PowerConnectivityCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )
    candidates = fitted_ic_power_output_coverage_configuration_candidates(observed, missing)
    assert tuple(item.evidence["reference"] for item in candidates) == (("U41",),)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_no_power_outputs_is_quiet_but_incomplete_inventory_stays_visible() -> None:
    observed = ic_supply_netlist()
    no_outputs = observed.model_copy(
        update={
            "pin_electrical_types": {
                pin: "output" if pin.endswith(".2") else electrical_type
                for pin, electrical_type in observed.pin_electrical_types.items()
            }
        }
    )
    missing = PowerConnectivityCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )
    assert not fitted_ic_power_output_coverage_configuration_candidates(no_outputs, missing)

    incomplete = observed.model_copy(
        update={"component_pin_numbers": {}, "pin_electrical_types": {}}
    )
    candidates = fitted_ic_power_output_coverage_configuration_candidates(incomplete, missing)
    assert tuple(item.evidence["reference"] for item in candidates) == (("U40",), ("U41",))
    assert all(item.evidence["native_pin_inventory_issues"] != ("none",) for item in candidates)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_findings_are_stable_under_component_and_pin_ordering() -> None:
    observed = ic_supply_netlist()
    reversed_observed = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "component_pin_numbers": {
                key: tuple(reversed(value))
                for key, value in reversed(tuple(observed.component_pin_numbers.items()))
            },
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )
    configuration = PowerConnectivityCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )

    expected = fitted_ic_power_output_coverage_configuration_candidates(observed, configuration)
    actual = fitted_ic_power_output_coverage_configuration_candidates(
        reversed_observed, configuration
    )

    assert actual == expected
