"""Review connector return coverage when no PCB return contract is configured."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisPending
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.design_lint_return_path_coverage_context import (
    pcb_return_path_coverage_configuration_from_project,
)
from kicad_tooling.hwrepo.design_lint_return_path_coverage_models import (
    PcbReturnPathCoverageConfiguration,
)
from kicad_tooling.hwrepo.design_lint_returns_pcb_contract import (
    connector_return_path_configuration_candidates,
)
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from tests.design_lint_fixtures.connector_coverage import db9_return_coverage
from tests.design_lint_fixtures.connector_return_cases import return_case_contracts

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "returns.pcb_contract_unconfigured"
ELECTRICAL_PATH = "projects/controller/tests/electrical.json"
NATIVE_NETLIST_SHA256 = "a" * 64


def _configuration(
    status: Literal["missing", "pending", "not_applicable", "required"] = "missing",
) -> PcbReturnPathCoverageConfiguration:
    if status == "missing":
        return PcbReturnPathCoverageConfiguration(
            status="missing", native_netlist_sha256=NATIVE_NETLIST_SHA256
        )
    reason = (
        "Synthetic return-path review is pending"
        if status == "pending"
        else "Synthetic board has no PCB return scope"
        if status == "not_applicable"
        else None
    )
    return PcbReturnPathCoverageConfiguration(
        status=status,
        electrical_requirements_path=ELECTRICAL_PATH,
        electrical_requirements_sha256="b" * 64,
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
        reason=reason,
    )


def _candidates(
    observed,
    *,
    configuration: PcbReturnPathCoverageConfiguration | None = None,
    coverage=None,
):
    return connector_return_path_configuration_candidates(
        observed,
        configuration or _configuration(),
        db9_return_coverage(observed) if coverage is None else coverage,
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_pending_pcb_return_contract_prompts_for_each_current_db9_connector() -> None:
    observed = return_case_contracts()["four-db9-fault"]

    candidates = _candidates(observed, configuration=_configuration("pending"))

    assert tuple(item.rule_id for item in candidates) == (RULE_ID,) * 4
    assert tuple(item.subject for item in candidates) == tuple(
        f"J{reference}: PCB return-path coverage is not configured" for reference in range(1, 5)
    )
    assert tuple(item.evidence["mapped_return_pins"] for item in candidates) == (
        ("J1.7", "J1.9"),
        ("J2.7", "J2.9"),
        ("J3.7", "J3.9"),
        ("J4.7", "J4.9"),
    )
    assert candidates[0].evidence["assigned_nets"] == (
        "J1.7=RETURN_PORT_1",
        "J1.9=RETURN_PORT_1",
    )
    assert candidates[0].evidence["interface_catalog_sha256"] == ("c" * 64,)
    assert candidates[0].evidence["native_netlist_sha256"] == (NATIVE_NETLIST_SHA256,)
    assert "The PCB return-path decision is pending" in candidates[0].message
    assert "does not infer that separate returns must be common" in candidates[0].message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_net_control_still_requests_authored_pcb_coverage() -> None:
    observed = return_case_contracts()["four-db9-control"]

    candidates = _candidates(observed)

    assert tuple(item.subject for item in candidates) == tuple(
        f"J{reference}: PCB return-path coverage is not configured" for reference in range(1, 5)
    )
    assert candidates[0].evidence["assigned_nets"] == (
        "J1.7=COMMON_RETURN",
        "J1.9=COMMON_RETURN",
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_authored_required_or_not_applicable_return_scope_suppresses_configuration_prompt() -> None:
    observed = return_case_contracts()["four-db9-fault"]

    assert not _candidates(observed, configuration=_configuration("required"))
    assert not _candidates(observed, configuration=_configuration("not_applicable"))
    assert not connector_return_path_configuration_candidates(observed, _configuration(), None)
    assert not connector_return_path_configuration_candidates(
        observed, None, db9_return_coverage(observed)
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_dnp_stale_unmatched_and_reasoned_open_returns_are_excluded() -> None:
    observed = return_case_contracts()["four-db9-fault"]
    open_observed = observed.model_copy(
        update={
            "nets": {
                **observed.nets,
                "RETURN_PORT_1": ("J1.9",),
            },
            "dnp_components": ("J2",),
        }
    )
    coverage = db9_return_coverage(
        open_observed,
        unconnected_pin_reasons={"J1": {"7": "Synthetic intentionally unused contact"}},
    )
    candidates = _candidates(open_observed, coverage=coverage)
    by_reference = {item.evidence["connector_reference"][0]: item for item in candidates}
    assert "J2" not in by_reference
    assert "J1.7" not in by_reference["J1"].evidence["mapped_return_pins"]
    assert set(by_reference) == {"J1", "J3", "J4"}

    stale_observed = observed.model_copy(
        update={
            "nets": {
                **observed.nets,
                "RETURN_PORT_1": ("J1.9",),
                "OTHER": ("J1.7",),
            },
        }
    )
    stale_candidates = _candidates(stale_observed, coverage=db9_return_coverage(observed))
    assert "J1" not in {item.evidence["connector_reference"][0] for item in stale_candidates}
    assert len(stale_candidates) == 3


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_and_source_bound_pending_context_states(tmp_path: Path) -> None:
    missing = pcb_return_path_coverage_configuration_from_project(
        tmp_path,
        ProjectConfig.model_construct(
            project_id="controller", kind=ProjectKind.PCB, electrical=None
        ),
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
    )
    assert missing.status == "missing"
    assert missing.native_netlist_sha256 == NATIVE_NETLIST_SHA256

    path = tmp_path / ELECTRICAL_PATH
    path.parent.mkdir(parents=True)
    write_model(
        path,
        ElectricalAnalysisContract(
            project_id="controller",
            ngspice_version="synthetic-not-run",
            grounding=AnalysisPending(reason="Synthetic grounding review is pending"),
            power=AnalysisPending(reason="Synthetic power review is pending"),
            high_frequency=AnalysisPending(reason="Synthetic high-frequency review is pending"),
            pcb_return_paths=AnalysisPending(reason="Review connector return domains"),
        ),
    )
    present = pcb_return_path_coverage_configuration_from_project(
        tmp_path,
        ProjectConfig.model_construct(
            project_id="controller", kind=ProjectKind.PCB, electrical=ELECTRICAL_PATH
        ),
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
    )
    assert present.status == "pending"
    assert present.reason == "Review connector return domains"
    assert present.electrical_requirements_path == ELECTRICAL_PATH
    assert present.native_netlist_sha256 == NATIVE_NETLIST_SHA256

    required_contract = ElectricalAnalysisContract(
        project_id="controller",
        ngspice_version="synthetic-not-run",
        grounding=AnalysisPending(reason="Synthetic grounding review is pending"),
        power=AnalysisPending(reason="Synthetic power review is pending"),
        high_frequency=AnalysisPending(reason="Synthetic high-frequency review is pending"),
        pcb_return_paths=PcbReturnPathsAnalysis(
            basis="Synthetic authored return-path contract",
            domains=(
                PcbReturnDomainRequirement(
                    id="db9-return",
                    basis="Synthetic common DB9 return domain",
                    topology="direct",
                    endpoints=(
                        PcbReturnEndpointRequirement(
                            pad="J1.7", net="RETURN_PORT_1", footprint="Synthetic:DB9"
                        ),
                        PcbReturnEndpointRequirement(
                            pad="J1.9", net="RETURN_PORT_1", footprint="Synthetic:DB9"
                        ),
                    ),
                ),
            ),
        ),
    )
    write_model(path, required_contract)
    configured = pcb_return_path_coverage_configuration_from_project(
        tmp_path,
        ProjectConfig.model_construct(
            project_id="controller", kind=ProjectKind.PCB, electrical=ELECTRICAL_PATH
        ),
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
    )
    assert configured.status == "required"
    assert configured.electrical_requirements_sha256 is not None


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_order_is_stable_under_native_netlist_mapping_order() -> None:
    observed = return_case_contracts()["four-db9-fault"]
    reordered = observed.model_copy(
        update={
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "components": dict(reversed(tuple(observed.components.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
        }
    )

    assert _candidates(reordered) == _candidates(observed)
