"""Build blocked reports for stale heuristic-coverage bindings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .control_input_models import ControlInputBiasHeuristicCoverage
from .design_lint_connectivity_snapshot import capture_connectivity_snapshot_if_available
from .design_lint_evaluation_types import (
    DesignLintEvaluationPreparationResult,
    DesignLintEvaluationRequest,
)
from .design_lint_pcb_evaluation_preparation import DesignLintPcbEvaluationPreparation
from .design_lint_report_models import DesignLintReport
from .design_lint_report_status_models import ReportStatusIssueGroup, project_report_status_issues
from .design_lint_rule_models import DesignLintRuleCatalog
from .external_protection_models import ExternalProtectionCoverageReport
from .i2c_pullup_models import I2cPullupHeuristicCoverage

CoverageBindingCause = Literal[
    "control_input_coverage_binding",
    "i2c_pullup_coverage_binding",
]


@dataclass(frozen=True, slots=True)
class DesignLintCoverageBindingFailure:
    """Typed cause and coverage evidence for one stale heuristic input."""

    cause: CoverageBindingCause
    message: str
    next_action: str
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage | None = None
    i2c_pullup_coverage: I2cPullupHeuristicCoverage | None = None

    def __post_init__(self) -> None:
        has_control = self.control_input_bias_coverage is not None
        has_i2c = self.i2c_pullup_coverage is not None
        if has_control == has_i2c:
            raise ValueError("A coverage-binding failure must carry exactly one theme result")
        if (self.cause == "control_input_coverage_binding") != has_control:
            raise ValueError("Coverage-binding cause must match its theme result")


def coverage_binding_failure_result(
    request: DesignLintEvaluationRequest,
    failure: DesignLintCoverageBindingFailure,
    *,
    catalog: DesignLintRuleCatalog,
    protection_issue: str | None,
    external_protection_coverage: ExternalProtectionCoverageReport | None,
    pcb_preparation: DesignLintPcbEvaluationPreparation,
) -> DesignLintEvaluationPreparationResult:
    """Return source-bound BLOCKED evidence without duplicating theme report wiring."""
    coach = request.coach
    snapshot = capture_connectivity_snapshot_if_available(
        project_id=request.project_id,
        observed=coach.observed,
        source_hashes=coach.source_hashes,
        netlist_sha256=coach.netlist_sha256,
        context=request.connectivity_snapshot_context,
    )
    status_issues = project_report_status_issues(
        (
            ReportStatusIssueGroup(
                messages=(failure.message,),
                cause_code=failure.cause,
            ),
            ReportStatusIssueGroup(
                messages=() if protection_issue is None else (protection_issue,),
            ),
        )
    )
    policy_identity = request.project_policy_identity
    return DesignLintEvaluationPreparationResult(
        report=DesignLintReport(
            schema_version=request.report_schema_version,
            status="BLOCKED",
            project_id=request.project_id,
            connectivity_snapshot=snapshot,
            project_manifest_sha256=(
                None if policy_identity is None else policy_identity.project_manifest_sha256
            ),
            policy_path=None if policy_identity is None else policy_identity.policy_path,
            policy_sha256=None if policy_identity is None else policy_identity.policy_sha256,
            source_hashes=coach.source_hashes,
            netlist_sha256=coach.netlist_sha256,
            native_summary=coach.native_summary,
            native_status=coach.native_status,
            native_netlist_evidence=request.native_netlist_report_evidence,
            rule_catalog=catalog,
            rule_overrides=request.policy.rules,
            pcb_drc_global_severity_source_scan=request.pcb_drc_global_severity_source_scan,
            pcb_dru_rule_report_source_scan=request.pcb_dru_rule_report_source_scan,
            pcb_drc_exclusion_report_source_scan=request.pcb_drc_exclusion_report_source_scan,
            control_input_bias_coverage=(
                failure.control_input_bias_coverage
                if failure.control_input_bias_coverage is not None
                else ControlInputBiasHeuristicCoverage()
            ),
            i2c_pullup_heuristic_coverage=(
                failure.i2c_pullup_coverage
                if failure.i2c_pullup_coverage is not None
                else I2cPullupHeuristicCoverage()
            ),
            external_protection_coverage=external_protection_coverage,
            pcb_decoupling=pcb_preparation.input_coverage.decoupling,
            pcb_signal_path_rules=pcb_preparation.input_coverage.signal_path,
            pcb_keepout_coverage=pcb_preparation.input_coverage.keepout,
            pcb_rf_module_antenna_coverage=pcb_preparation.input_coverage.rf_antenna,
            pcb_touch_pad_clearance_coverage=(pcb_preparation.input_coverage.touch_pad_clearance),
            pcb_track_width=pcb_preparation.mapped_coverage.track_width,
            status_basis=status_issues.basis,
            issues=status_issues.issues,
            next_actions=(failure.next_action,),
        )
    )
