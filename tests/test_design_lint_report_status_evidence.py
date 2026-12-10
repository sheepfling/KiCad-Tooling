"""Shared status classification across evaluation and restored reports."""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path
from typing import Literal, get_type_hints

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.control_input_models import ControlInputBiasHeuristicCoverage
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationCandidates,
    DesignLintEvaluationRequest,
    DesignLintFindingDisposition,
    DesignLintResolvedCoverage,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_status_evidence import (
    DesignLintResolvedCoverage as CanonicalResolvedCoverage,
)
from kicad_tooling.hwrepo.design_lint_report_status_evidence import (
    DesignLintStatusEvidence,
    classify_design_lint_status_evidence,
)
from kicad_tooling.hwrepo.design_lint_report_status_resolution import (
    ReportStatusResolutionInput,
    resolve_design_lint_report_status,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    ReportStatusCoverageEvidence,
)
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupHeuristicCoverage
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

REPOSITORY = Path(__file__).resolve().parents[1]
TOOLING = REPOSITORY / "kicad_tooling"
STATUS_OWNER = TOOLING / "hwrepo" / "design_lint_report_status_validation.py"
RESOLUTION_OWNER = TOOLING / "hwrepo" / "design_lint_report_status_resolution.py"
STATUS_EVIDENCE_OWNER = TOOLING / "hwrepo" / "design_lint_report_status_evidence.py"
EVALUATION_OWNER = TOOLING / "hwrepo" / "design_lint_evaluation_report.py"


def _finding(*, mode: Literal["review", "block"] = "review") -> DesignLintFinding:
    return DesignLintFinding(
        rule_id="connector.repeated_pin_function",
        fingerprint="a" * 64,
        subject="J1.1 / J2.1",
        message="Repeated connector pins need review",
        evidence={"pins": ("J1.1", "J2.1")},
        mode=mode,
        disposition="OPEN",
    )


def _status_resolution_input(
    *findings: DesignLintFinding,
    peer_context_issues: tuple[str, ...] = (),
) -> ReportStatusResolutionInput:
    request = DesignLintEvaluationRequest(
        project_id="synthetic-board",
        coach=ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-board",
            source_hashes={"board.kicad_sch": "a" * 64},
            observed=NetlistContract(components={}, nets={}),
            netlist_sha256="b" * 64,
        ),
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
    )
    preparation = prepare_evaluation(request)
    assert preparation.prepared is not None
    prepared = preparation.prepared
    candidates = DesignLintEvaluationCandidates(
        items=(),
        connector_peer_pin_coverage=None,
        component_peer_pin_coverage=(),
        digital_peer_voltage_coverage=(),
        usb_peer_reference_coverage=None,
        serial_peer_reference_coverage=None,
        i2c_peer_reference_coverage=None,
        spi_peer_reference_coverage=None,
        can_peer_reference_coverage=None,
        rs485_peer_reference_coverage=None,
        mapped_check_runs=(),
    )
    return ReportStatusResolutionInput(
        disposition=DesignLintFindingDisposition(seen=frozenset(), findings=tuple(findings)),
        coverage=prepared.coverage,
        candidate_results=candidates,
        component_role_resolution=prepared.component_role_resolution,
        complementary_alias_resolution=prepared.complementary_alias_resolution,
        peer_context_binding=replace(prepared.peer_context_binding, issues=peer_context_issues),
    )


def test_full_status_resolution_preserves_blocked_fail_review_precedence() -> None:
    assert resolve_design_lint_report_status(_status_resolution_input()) == "PASS"
    assert resolve_design_lint_report_status(_status_resolution_input(_finding())) == "REVIEW"
    assert resolve_design_lint_report_status(_status_resolution_input(_finding(mode="block"))) == (
        "FAIL"
    )
    blocked = _status_resolution_input(
        _finding(mode="block"),
        peer_context_issues=("stale peer context",),
    )
    assert resolve_design_lint_report_status(blocked) == "BLOCKED"


@pytest.mark.parametrize(
    ("control_input_bias", "i2c_pullup_heuristic"),
    (
        (
            ControlInputBiasHeuristicCoverage(
                status="BLOCKED", issue="Control-input source identity is stale"
            ),
            None,
        ),
        (
            None,
            I2cPullupHeuristicCoverage(
                status="BLOCKED", issue="I2C pull-up source identity is stale"
            ),
        ),
    ),
)
def test_evaluator_uses_shared_classifier_for_blocked_heuristic_coverage(
    control_input_bias: ControlInputBiasHeuristicCoverage | None,
    i2c_pullup_heuristic: I2cPullupHeuristicCoverage | None,
) -> None:
    inputs = _status_resolution_input()
    status_input = replace(
        inputs,
        coverage=replace(
            inputs.coverage,
            control_input_bias=(
                inputs.coverage.control_input_bias
                if control_input_bias is None
                else control_input_bias
            ),
            i2c_pullup_heuristic=(
                inputs.coverage.i2c_pullup_heuristic
                if i2c_pullup_heuristic is None
                else i2c_pullup_heuristic
            ),
        ),
    )

    assert resolve_design_lint_report_status(status_input) == "BLOCKED"


def test_report_status_routes_share_one_typed_coverage_classifier() -> None:
    status_input = _status_resolution_input()
    candidates = status_input.candidate_results
    evidence = DesignLintStatusEvidence(
        coverage=status_input.coverage,
        connector_peer_pin_coverage=candidates.connector_peer_pin_coverage,
        mapped_check_runs=candidates.mapped_check_runs,
    )
    facts = classify_design_lint_status_evidence(evidence)

    assert not facts.blocked_evidence
    assert not facts.review_evidence
    assert DesignLintResolvedCoverage is CanonicalResolvedCoverage
    assert ReportStatusCoverageEvidence is CanonicalResolvedCoverage


def test_evaluator_delegates_status_to_typed_owner() -> None:
    assert len(RESOLUTION_OWNER.read_text(encoding="utf-8").splitlines()) < 500
    assert (
        get_type_hints(resolve_design_lint_report_status)["inputs"] is ReportStatusResolutionInput
    )
    resolution_fields = get_type_hints(ReportStatusResolutionInput)
    assert resolution_fields["coverage"] is DesignLintResolvedCoverage
    assert resolution_fields["disposition"] is DesignLintFindingDisposition
    assert resolution_fields["candidate_results"] is DesignLintEvaluationCandidates

    tree = ast.parse(EVALUATION_OWNER.read_text(encoding="utf-8"))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "resolve_design_lint_report_status"
    ]
    assert len(calls) == 1
    assert len(calls[0].args) == 1
    assert not calls[0].keywords
    status_input = calls[0].args[0]
    assert isinstance(status_input, ast.Call)
    assert isinstance(status_input.func, ast.Name)
    assert status_input.func.id == "ReportStatusResolutionInput"


def test_evaluator_and_restorer_delegate_coverage_classification_to_one_owner() -> None:
    assert len(STATUS_EVIDENCE_OWNER.read_text(encoding="utf-8").splitlines()) < 500
    owner_tree = ast.parse(STATUS_EVIDENCE_OWNER.read_text(encoding="utf-8"))
    owner_imports = {
        node.module or "" for node in ast.walk(owner_tree) if isinstance(node, ast.ImportFrom)
    }
    assert not any(
        "design_lint_evaluation_types" in module or "design_lint_report_models" in module
        for module in owner_imports
    )
    for path in (STATUS_OWNER, RESOLUTION_OWNER):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "classify_design_lint_status_evidence"
        ]
        assert len(calls) == 1
        coverage_status_comparisons = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Compare)
            and isinstance(node.left, ast.Attribute)
            and node.left.attr == "status"
            and any(
                isinstance(comparator, ast.Constant)
                and comparator.value
                in {"BLOCKED", "COMPLETE", "INCOMPLETE", "PARTIAL", "UNSUPPORTED"}
                for comparator in node.comparators
            )
        ]
        assert not coverage_status_comparisons
