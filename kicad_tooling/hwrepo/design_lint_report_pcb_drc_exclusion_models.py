"""Report-owned typed extension for retained per-violation DRC exclusions."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, Self, cast

from pydantic import model_validator

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_pcb_drc_exclusion_validation import (
    validate_pcb_drc_exclusion_report_sources,
)
from .design_lint_report_status_validation import ReportSchemaVersion, ReportStatus
from .model_primitives import Digest, RepositoryPath, StrictModel
from .pcb_drc_exclusion_report_source_models import PcbDrcExclusionReportSourceScan


class _PcbDrcExclusionReportContext(Protocol):
    findings: tuple[DesignLintFinding, ...]
    source_hashes: Mapping[RepositoryPath, Digest]
    status: ReportStatus
    schema_version: ReportSchemaVersion


class PcbDrcExclusionReportModel(StrictModel):
    """Reusable report base for schema-65 exclusion source replay."""

    pcb_drc_exclusion_report_source_scan: PcbDrcExclusionReportSourceScan | None = None

    @model_validator(mode="after")
    def pcb_drc_exclusion_rows_are_replayed(self) -> Self:
        """Bind the scan to report hashes and replay its full candidate projection."""
        context = cast(_PcbDrcExclusionReportContext, self)
        validate_pcb_drc_exclusion_report_sources(
            findings=context.findings,
            source_scan=self.pcb_drc_exclusion_report_source_scan,
            source_hashes=context.source_hashes,
            report_status=context.status,
            schema_version=context.schema_version,
            findings_complete=context.status != "BLOCKED" or bool(context.findings),
        )
        return self
