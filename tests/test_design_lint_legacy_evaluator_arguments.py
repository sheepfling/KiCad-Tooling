"""Keep the design-lint compatibility keyword contract explicit and accurate."""

from __future__ import annotations

from typing import get_args, get_type_hints

import pytest

from kicad_tooling.hwrepo import design_lint_evaluator
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationRequest,
    LegacyDesignLintEvaluationArguments,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.architecture]


def test_legacy_keyword_contract_includes_forwarded_electrical_source_identity() -> None:
    argument_types = get_type_hints(LegacyDesignLintEvaluationArguments)
    evaluator_types = get_type_hints(design_lint_evaluator.evaluate, include_extras=True)

    assert argument_types["electrical_contract_source_identity"] == (
        ElectricalContractSourceIdentity | None
    )
    assert get_args(evaluator_types["legacy_arguments"]) == (LegacyDesignLintEvaluationArguments,)
    assert {
        "pcb_dru_rule_candidates",
        "pcb_native_drc_candidates",
        "current_pcb_drc_source_identity",
        "pcb_thermal_via_coverage",
        "electrical_contract_source_identity",
    } == set(argument_types)


def test_legacy_evaluator_forwards_electrical_source_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project_id = "synthetic-legacy-evaluator-source"
    identity = ElectricalContractSourceIdentity(
        path="project/electrical-contract.toml",
        sha256="c" * 64,
    )
    coach = ContractCoachReport(status="READY_FOR_REVIEW", project_id=project_id)
    captured: list[DesignLintEvaluationRequest] = []

    def capture_request(request: DesignLintEvaluationRequest) -> None:
        captured.append(request)

    monkeypatch.setattr(design_lint_evaluator, "evaluate_request", capture_request)

    design_lint_evaluator.evaluate(
        project_id,
        coach,
        DesignLintPolicy(),
        electrical_contract_source_identity=identity,
    )

    assert len(captured) == 1
    assert captured[0].electrical_contract_source_identity == identity
