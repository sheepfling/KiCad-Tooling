"""Blocked design-lint report for unavailable source-bound native evidence."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .contract_coach_models import ContractCoachReport
from .design_lint_component_coverage import ComponentMapCoverage
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_pcb_coverage_policy import PcbMappedCoveragePolicyState
from .design_lint_pcb_geometry_coverage_policy import PcbInputCoveragePolicyState
from .design_lint_report_evidence_validation import ProjectPolicySourceIdentity
from .design_lint_report_models import DesignLintReport
from .design_lint_report_status_models import (
    ReportStatusIssueGroup,
    project_report_status_issues,
)
from .design_lint_report_status_validation import CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION
from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .external_protection_models import ExternalProtectionCoverageReport
from .pcb_drc_models import PcbDifferentialPairRuleCoverageReport
from .pcb_keepout_models import (
    PcbKeepoutCoverageReport,
)
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import (
    PcbSwitchingLoopCoverageReport,
)
from .stm32_pin_map_models import Stm32PinMapCoverageReport


@dataclass(frozen=True, slots=True)
class DesignLintMissingEvidenceInput:
    """Inputs already normalized for a report that cannot inspect a netlist."""

    project_id: str
    coach: ContractCoachReport
    rule_modes: DesignLintRuleModeIndex
    component_map_coverage: ComponentMapCoverage
    stm32_pin_map_coverage: Stm32PinMapCoverageReport
    pcb_input_coverage: PcbInputCoveragePolicyState
    pcb_mapped_coverage: PcbMappedCoveragePolicyState
    external_protection_coverage: ExternalProtectionCoverageReport
    project_policy_identity: ProjectPolicySourceIdentity | None = None
    connectivity_snapshot: DesignLintConnectivitySnapshot | None = None


def missing_evidence_report(data: DesignLintMissingEvidenceInput) -> DesignLintReport:
    """Describe each configured review that lacks the native evidence it needs."""
    policy = data.rule_modes.policy
    coach = data.coach
    pcb_input = data.pcb_input_coverage
    pcb_mapped = data.pcb_mapped_coverage
    component_map_coverage = data.component_map_coverage
    pcb_decoupling_coverage = pcb_input.decoupling
    pcb_track_width_coverage = pcb_mapped.track_width
    loop_map = pcb_mapped.switching_loop_map
    loop_mode = pcb_mapped.switching_loop_mode
    if loop_map is None:
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport()
    elif loop_mode == "off":
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport(
            status="DISABLED", mode=loop_mode
        )
    else:
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport(
            status="BLOCKED",
            mode=loop_mode,
            map_sha256=hashlib.sha256(loop_map.model_dump_json().encode("utf-8")).hexdigest(),
            issue=(
                "Source-bound native PCB stack and copper evidence is unavailable for "
                "switching-loop review"
            ),
        )
    if policy.pcb_differential_pair_rule_map is None:
        pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport()
    elif pcb_mapped.differential_pair_mode == "off":
        pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
            status="DISABLED",
            mode=pcb_mapped.differential_pair_mode,
            map_sha256=pcb_mapped.differential_pair_map_sha256,
        )
    else:
        pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
            status="BLOCKED",
            mode=pcb_mapped.differential_pair_mode,
            map_sha256=pcb_mapped.differential_pair_map_sha256,
            issue=(
                "Source-bound native DRC evidence is unavailable for differential-pair "
                "rule coverage"
            ),
        )
    issue_groups = [
        ReportStatusIssueGroup(
            messages=coach.issues or ("Source-bound netlist evidence is unavailable",),
            cause_code="netlist_evidence_unavailable",
        )
    ]
    if data.external_protection_coverage.issue is not None:
        issue_groups.append(
            ReportStatusIssueGroup(messages=(data.external_protection_coverage.issue,))
        )
    if policy.component_role_map is not None:
        issue_groups.append(
            ReportStatusIssueGroup(
                messages=(
                    (
                        "The project component role map cannot be checked without source-bound "
                        "native netlist evidence."
                    ),
                ),
                cause_code="component_role_resolution",
            )
        )
    if policy.complementary_pin_function_alias_map is not None:
        issue_groups.append(
            ReportStatusIssueGroup(
                messages=(
                    (
                        "The project complementary pin-function alias map cannot be checked "
                        "without source-bound native netlist evidence."
                    ),
                ),
                cause_code="complementary_alias_resolution",
            )
        )
    status_issue_projection = project_report_status_issues(tuple(issue_groups))
    return DesignLintReport(
        schema_version=CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
        status="BLOCKED",
        project_id=data.project_id,
        connectivity_snapshot=data.connectivity_snapshot,
        project_manifest_sha256=(
            None
            if data.project_policy_identity is None
            else data.project_policy_identity.project_manifest_sha256
        ),
        policy_path=(
            None
            if data.project_policy_identity is None
            else data.project_policy_identity.policy_path
        ),
        policy_sha256=(
            None
            if data.project_policy_identity is None
            else data.project_policy_identity.policy_sha256
        ),
        source_hashes=coach.source_hashes,
        netlist_sha256=coach.netlist_sha256,
        rule_catalog=data.rule_modes.catalog,
        rule_overrides=tuple(data.rule_modes.overrides.values()),
        native_summary=coach.native_summary,
        native_status=coach.native_status,
        i2c_address_coverage=component_map_coverage.i2c_address,
        crystal_network_coverage=component_map_coverage.crystal_network,
        regulator_feedback_coverage=component_map_coverage.regulator_feedback,
        signal_divider_coverage=component_map_coverage.signal_divider,
        rc_filter_coverage=component_map_coverage.rc_filter,
        connector_return_distribution=component_map_coverage.connector_return_distribution,
        external_protection_coverage=data.external_protection_coverage,
        pcb_decoupling=pcb_decoupling_coverage,
        pcb_protection_path=pcb_mapped.protection_path,
        pcb_track_width=pcb_track_width_coverage,
        pcb_reference_plane=pcb_mapped.reference_plane,
        pcb_switching_loop=pcb_switching_loop_coverage,
        pcb_differential_pair_rules=pcb_differential_pair_coverage,
        pcb_signal_path_rules=pcb_input.signal_path,
        pcb_keepout_coverage=pcb_input.keepout or PcbKeepoutCoverageReport(),
        pcb_rf_module_antenna_coverage=(pcb_input.rf_antenna or PcbRfModuleAntennaCoverageReport()),
        pcb_touch_pad_clearance_coverage=pcb_input.touch_pad_clearance,
        stm32_pin_map_coverage=data.stm32_pin_map_coverage,
        status_basis=status_issue_projection.basis,
        issues=status_issue_projection.issues,
        next_actions=("Repair the native evidence, then rerun design lint.",),
    )
