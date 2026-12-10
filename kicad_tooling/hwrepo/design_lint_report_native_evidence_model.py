"""Validate native-netlist evidence fields shared by source-bound reports."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, Protocol, Self, cast

from pydantic import model_validator

from .design_lint_report_native_evidence_models import NativeNetlistReportEvidence
from .design_lint_report_pcb_drc_exclusion_models import PcbDrcExclusionReportModel
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest, Identifier, RepositoryPath
from .source_state_models import freeze_path_digest_inventory


class _DesignLintReportNativeEvidenceContext(Protocol):
    """Fields needed to bind an accepted native netlist to its selected project."""

    schema_version: ReportSchemaVersion
    source_hashes: Mapping[RepositoryPath, Digest]
    native_netlist_evidence: NativeNetlistReportEvidence | None
    project_id: Identifier
    native_summary: str | None
    native_status: Literal["PASS", "FAIL"] | None
    netlist_sha256: Digest | None


class DesignLintReportNativeEvidenceModel(PcbDrcExclusionReportModel):
    """Attach source-hash freezing and native evidence checks to a report model."""

    @model_validator(mode="after")
    def native_netlist_evidence_is_bound(self) -> Self:
        """Freeze source identity, then align accepted native artifacts to it."""
        context = cast(_DesignLintReportNativeEvidenceContext, self)
        object.__setattr__(
            self, "source_hashes", freeze_path_digest_inventory(context.source_hashes)
        )
        evidence = context.native_netlist_evidence
        if evidence is None:
            if context.schema_version == "14":
                raise ValueError("Design-lint report schema v14 requires native netlist evidence")
            return self
        if not report_schema_is_at_least(context.schema_version, 14):
            raise ValueError("Native netlist report evidence requires schema version 14 through 23")
        if evidence.project_id != context.project_id:
            raise ValueError("Native netlist report evidence must match the report project")
        if evidence.summary_path != context.native_summary:
            raise ValueError("Native netlist evidence summary path must match the report summary")
        if evidence.summary_status != context.native_status:
            raise ValueError("Native netlist evidence status must match the report status")
        if evidence.artifact_identity.netlist_sha256 != context.netlist_sha256:
            raise ValueError("Native artifact netlist hash must match report netlist digest")
        return self
