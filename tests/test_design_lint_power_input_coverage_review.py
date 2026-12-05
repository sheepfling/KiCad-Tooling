"""Review prompts for fitted IC inputs without authored coverage policy."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.design_lint_power_input_coverage_context import (
    power_input_coverage_configuration_from_project,
)
from kicad_tooling.hwrepo.design_lint_power_input_coverage_models import (
    PowerInputCoverageConfiguration,
)
from kicad_tooling.hwrepo.design_lint_power_input_coverage_review import (
    fitted_ic_power_input_coverage_configuration_candidates,
)
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from tests.power_connectivity_ic_supply_support import (
    ic_power_input_connectivity_requirement,
    ic_supply_connectivity_requirement,
    ic_supply_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]

RULE_ID = "power.ic_power_input_coverage_unconfigured"
ELECTRICAL_PATH = "projects/controller/tests/electrical.json"
NATIVE_NETLIST_SHA256 = "a" * 64


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_contract_prompts_for_each_fitted_ic_power_input() -> None:
    observed = ic_supply_netlist()
    configuration = PowerInputCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )

    candidates = fitted_ic_power_input_coverage_configuration_candidates(observed, configuration)

    assert tuple(item.subject for item in candidates) == (
        "U40: IC power-input coverage is not configured",
        "U41: IC power-input coverage is not configured",
    )
    assert tuple(item.evidence["native_power_input_pins"] for item in candidates) == (
        ("U40.1",),
        ("U41.1",),
    )
    assert all("does not infer" in item.message for item in candidates)
    assert all("or PCB continuity" in item.message for item in candidates)
    assert all(
        item.evidence["native_netlist_sha256"] == (NATIVE_NETLIST_SHA256,) for item in candidates
    )
    assert all(
        item.evidence["electrical_requirements_path"] == ("not-configured",) for item in candidates
    )


@pytest.mark.parametrize(
    ("power_connectivity", "expected_status", "expected_reason"),
    [
        (
            None,
            "unconfigured",
            None,
        ),
        (
            ic_supply_connectivity_requirement().model_copy(
                update={
                    "component_supply_pin_coverage": "off",
                    "component_power_input_coverage": "off",
                }
            ),
            "unconfigured",
            None,
        ),
        (
            AnalysisPending(reason="Synthetic project review is not complete"),
            "pending",
            "Synthetic project review is not complete",
        ),
    ],
    ids=("missing-decision", "coverage-modes-off", "pending"),
)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_pending_or_disabled_coverage_prompts_with_source_identity(
    tmp_path: Path,
    power_connectivity: (
        PowerConnectivityAnalysis | AnalysisPending | AnalysisNotApplicable | None
    ),
    expected_status: str,
    expected_reason: str | None,
) -> None:
    configuration = _configuration_from_contract(tmp_path, power_connectivity)

    assert configuration.status == expected_status
    assert configuration.electrical_requirements_path == ELECTRICAL_PATH
    assert configuration.electrical_requirements_sha256 is not None
    assert configuration.native_netlist_sha256 == NATIVE_NETLIST_SHA256
    assert configuration.power_connectivity_configured is (
        power_connectivity is not None
        and not isinstance(power_connectivity, (AnalysisPending, AnalysisNotApplicable))
    )
    assert configuration.reason == expected_reason
    candidates = fitted_ic_power_input_coverage_configuration_candidates(
        ic_supply_netlist(), configuration
    )
    assert len(candidates) == 2
    assert all(
        item.evidence["electrical_requirements_path"] == (ELECTRICAL_PATH,) for item in candidates
    )
    assert all(
        item.evidence["electrical_requirements_sha256"]
        == (configuration.electrical_requirements_sha256,)
        for item in candidates
    )
    if expected_reason:
        assert all(expected_reason in item.message for item in candidates)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_required_input_or_supply_coverage_suppresses_configuration_prompt(
    tmp_path: Path,
) -> None:
    for requirement in (
        ic_power_input_connectivity_requirement(),
        ic_supply_connectivity_requirement(),
    ):
        configuration = _configuration_from_contract(tmp_path, requirement)
        assert configuration.status == "required"
        assert configuration.coverage_mode in {
            "component_power_input_coverage",
            "component_supply_pin_coverage",
        }
        assert not fitted_ic_power_input_coverage_configuration_candidates(
            ic_supply_netlist(), configuration
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_explicit_not_applicable_and_dnp_controls_are_quiet(tmp_path: Path) -> None:
    not_applicable = _configuration_from_contract(
        tmp_path,
        AnalysisNotApplicable(
            reason="Synthetic board has no IC power-input coverage scope",
            mode="not_applicable",
        ),
    )
    assert not fitted_ic_power_input_coverage_configuration_candidates(
        ic_supply_netlist(), not_applicable
    )

    dnp_observed = ic_supply_netlist().model_copy(update={"dnp_components": ("U40",)})
    missing = PowerInputCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )
    candidates = fitted_ic_power_input_coverage_configuration_candidates(dnp_observed, missing)
    assert tuple(item.evidence["reference"] for item in candidates) == (("U41",),)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_no_ic_power_inputs_means_no_configuration_prompt() -> None:
    observed = ic_supply_netlist()
    observed = observed.model_copy(
        update={
            "pin_electrical_types": {
                pin: "input" if pin.endswith(".1") else electrical_type
                for pin, electrical_type in observed.pin_electrical_types.items()
            }
        }
    )
    missing = PowerInputCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )

    assert not fitted_ic_power_input_coverage_configuration_candidates(observed, missing)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_incomplete_native_inventory_prompts_for_review() -> None:
    observed = ic_supply_netlist().model_copy(
        update={
            "component_pin_numbers": {},
            "pin_electrical_types": {},
        }
    )
    missing = PowerInputCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )

    candidates = fitted_ic_power_input_coverage_configuration_candidates(observed, missing)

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
    configuration = PowerInputCoverageConfiguration(
        status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
    )

    expected = fitted_ic_power_input_coverage_configuration_candidates(observed, configuration)
    actual = fitted_ic_power_input_coverage_configuration_candidates(
        reversed_observed, configuration
    )

    assert actual == expected


def _configuration_from_contract(
    root: Path,
    power_connectivity: (
        PowerConnectivityAnalysis | AnalysisPending | AnalysisNotApplicable | None
    ),
) -> PowerInputCoverageConfiguration:
    requirements_path = root / ELECTRICAL_PATH
    requirements_path.parent.mkdir(parents=True, exist_ok=True)
    contract = ElectricalAnalysisContract(
        project_id="controller",
        ngspice_version="synthetic-not-run",
        grounding=AnalysisPending(reason="Synthetic grounding review is pending"),
        power=AnalysisPending(reason="Synthetic power analysis is pending"),
        high_frequency=AnalysisPending(reason="Synthetic high-frequency analysis is pending"),
        power_connectivity=power_connectivity,
    )
    write_model(requirements_path, contract)
    config = ProjectConfig.model_construct(
        project_id="controller",
        kind=ProjectKind.PCB,
        electrical=ELECTRICAL_PATH,
    )
    return power_input_coverage_configuration_from_project(
        root,
        config,
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
    )
