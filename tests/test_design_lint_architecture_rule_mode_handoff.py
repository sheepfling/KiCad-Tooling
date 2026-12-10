"""Keep the project-captured rule-mode index through evaluator preparation."""

from __future__ import annotations

import ast
from dataclasses import fields
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationPreparation,
    DesignLintEvaluationRequest,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_missing_evidence import DesignLintMissingEvidenceInput
from kicad_tooling.hwrepo.design_lint_policy_indexes import DesignLintPolicyIndexes
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.project_models import ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]
ROOT = Path(__file__).parents[1]


def test_preparation_keeps_catalog_and_policy_indexes_on_rule_modes() -> None:
    field_names = {item.name for item in fields(DesignLintEvaluationPreparation)}

    assert "catalog" not in field_names
    assert "ignores" not in field_names


def _request(
    policy: DesignLintPolicy,
    rule_modes: DesignLintRuleModeIndex,
) -> DesignLintEvaluationRequest:
    return DesignLintEvaluationRequest(
        project_id="typed-rule-mode-project",
        coach=ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="typed-rule-mode-project",
            project_kind=ProjectKind.SCHEMATIC,
            source_hashes={},
            observed=NetlistContract(components={}, nets={}),
            netlist_sha256=None,
        ),
        policy=policy,
        component_map_coverage=ComponentMapCoverageInputs(),
        rule_modes=rule_modes,
    )


def test_preparation_reuses_the_request_rule_mode_index_and_its_owners() -> None:
    policy = DesignLintPolicy()
    policy_indexes = DesignLintPolicyIndexes(policy)
    catalog = rule_catalog()
    rule_modes = DesignLintRuleModeIndex(catalog, policy_indexes)
    request = _request(policy, rule_modes)

    assert request.rule_modes is rule_modes
    assert rule_modes.policy_indexes is policy_indexes
    result = prepare_evaluation(request)

    assert result.prepared is not None
    assert result.prepared.rule_modes is rule_modes
    assert result.prepared.rule_modes.catalog is catalog
    assert result.prepared.request.rule_modes is rule_modes


def test_missing_evidence_input_uses_one_policy_and_catalog_owner() -> None:
    assert tuple(item.name for item in fields(DesignLintMissingEvidenceInput)) == (
        "project_id",
        "coach",
        "rule_modes",
        "stm32_pin_map_coverage",
        "pcb_input_coverage",
        "pcb_mapped_coverage",
        "external_protection_coverage",
        "project_policy_identity",
        "connectivity_snapshot",
    )
    assert "catalog" not in DesignLintMissingEvidenceInput.__dataclass_fields__
    assert "policy" not in DesignLintMissingEvidenceInput.__dataclass_fields__


def test_request_rejects_rule_modes_from_a_distinct_policy_snapshot() -> None:
    policy = DesignLintPolicy()
    captured_indexes = DesignLintPolicyIndexes(policy)
    rule_modes = DesignLintRuleModeIndex(rule_catalog(), captured_indexes)
    other_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="component.peer_power_output_unconnected",
                mode="off",
                reason="Use a distinct project policy snapshot.",
            ),
        )
    )

    with pytest.raises(ValueError, match="different policy snapshot"):
        _request(other_policy, rule_modes)


def test_project_inspection_passes_one_mode_index_to_scan_and_all_evaluations() -> None:
    path = ROOT / "kicad_tooling/hwrepo/design_lint_project_inspection.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    assignment = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "design_lint_rule_modes"
            for target in node.targets
        )
    )
    assert isinstance(assignment.value, ast.Call)
    assert isinstance(assignment.value.func, ast.Name)
    assert assignment.value.func.id == "DesignLintRuleModeIndex"

    scan_call = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_schematic_geometry"
    )
    scan_mode = next(item.value for item in scan_call.keywords if item.arg == "rule_modes")
    evaluation_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "DesignLintEvaluationRequest"
    ]
    evaluation_modes = [
        next(item.value for item in call.keywords if item.arg == "rule_modes")
        for call in evaluation_calls
    ]
    assert isinstance(scan_mode, ast.Name) and scan_mode.id == "design_lint_rule_modes"
    assert len(evaluation_calls) == 2
    assert all(isinstance(mode, ast.Name) and mode.id == scan_mode.id for mode in evaluation_modes)
    assert all(
        not any(keyword.arg == "policy_indexes" for keyword in call.keywords)
        for call in evaluation_calls
    )
    assert assignment.lineno < min(call.lineno for call in evaluation_calls)
