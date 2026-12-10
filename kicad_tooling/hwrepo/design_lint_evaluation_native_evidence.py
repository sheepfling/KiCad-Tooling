"""Bind captured native netlist hashes to the accepted project report route."""

from __future__ import annotations

from .contract_coach_models import ContractCoachReport
from .design_lint_report_native_evidence_models import NativeNetlistReportEvidence
from .model_primitives import Identifier
from .native_netlist_evidence_models import NativeNetlistEvidenceIdentity


def native_netlist_report_evidence_for_project(
    *,
    requested_project_id: Identifier,
    coach: ContractCoachReport,
    artifact_identity: NativeNetlistEvidenceIdentity | None,
) -> NativeNetlistReportEvidence | None:
    """Expose native artifact identity only after matching coach evidence is accepted."""
    if (
        artifact_identity is None
        or coach.status != "READY_FOR_REVIEW"
        or coach.native_summary is None
        or coach.native_status is None
        or coach.netlist_sha256 is None
    ):
        return None
    if artifact_identity.netlist_sha256 != coach.netlist_sha256:
        raise ValueError("Native artifact netlist hash must match the coach netlist digest")
    if coach.project_id != requested_project_id:
        return None
    return NativeNetlistReportEvidence(
        project_id=requested_project_id,
        summary_path=coach.native_summary,
        summary_status=coach.native_status,
        artifact_identity=artifact_identity,
    )
