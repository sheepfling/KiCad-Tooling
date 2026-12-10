"""Keep prepared PCB candidate inputs bound to the admitted request."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationPreparation,
    DesignLintEvaluationRequest,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.project_models import ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def _prepared_pcb_evaluation() -> DesignLintEvaluationPreparation:
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-pcb-project",
        project_kind=ProjectKind.PCB,
        observed=NetlistContract(components={}, nets={}),
        netlist_sha256="a" * 64,
    )
    result = prepare_evaluation(
        DesignLintEvaluationRequest(
            project_id=coach.project_id,
            coach=coach,
            policy=DesignLintPolicy(),
            component_map_coverage=ComponentMapCoverageInputs(),
        )
    )
    assert result.prepared is not None
    return result.prepared


def test_prepared_pcb_candidate_project_scope_cannot_drift() -> None:
    prepared = _prepared_pcb_evaluation()
    detached_pcb = replace(prepared.candidate_inputs.pcb, is_pcb_project=False)

    with pytest.raises(ValueError, match="match admitted coverage and project inputs"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, pcb=detached_pcb),
        )


def test_prepared_pcb_candidate_route_cannot_add_unadmitted_drc_candidates() -> None:
    prepared = _prepared_pcb_evaluation()
    unadmitted = Candidate(
        rule_id="pcb.custom_drc_rule_ignored",
        subject="unadmitted DRC candidate",
        message="Candidate was not included in the evaluation request.",
        evidence={"source_path": ("board.kicad_dru",)},
    )
    detached_pcb = replace(
        prepared.candidate_inputs.pcb,
        dru_rule_candidates=(unadmitted,),
    )

    with pytest.raises(ValueError, match="match admitted coverage and project inputs"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, pcb=detached_pcb),
        )


def test_prepared_pcb_candidate_coverage_cannot_drift_from_normalized_state() -> None:
    prepared = _prepared_pcb_evaluation()
    measurements = prepared.candidate_inputs.pcb.measurements
    detached_decoupling = measurements.decoupling.model_copy(
        update={"status": "BLOCKED", "issue": "Detached prepared report."}
    )
    detached_measurements = replace(measurements, decoupling=detached_decoupling)
    detached_pcb = replace(
        prepared.candidate_inputs.pcb,
        measurements=detached_measurements,
    )

    with pytest.raises(ValueError, match="match admitted coverage and project inputs"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, pcb=detached_pcb),
        )
