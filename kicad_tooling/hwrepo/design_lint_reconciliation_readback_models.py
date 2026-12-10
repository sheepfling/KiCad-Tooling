"""Typed exact-report readback for a design-lint reconciliation operation."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .design_lint_reconciliation_identity import (
    design_lint_report_evidence_sha256,
    design_lint_report_sha256,
    ordered_design_lint_findings,
)
from .design_lint_reconciliation_models import DesignLintReconciliationReport
from .design_lint_report_models import DesignLintReport
from .model_primitives import StrictModel


class DesignLintReconciliationReadback(StrictModel):
    """A compact comparison bound to the exact current report from that scan."""

    schema_version: Literal["1"] = "1"
    reconciliation: DesignLintReconciliationReport
    current_report: DesignLintReport

    @model_validator(mode="after")
    def current_report_matches_reconciliation(self) -> DesignLintReconciliationReadback:
        result = self.reconciliation
        report = self.current_report
        if design_lint_report_sha256(report) != result.current_report_sha256:
            raise ValueError(
                "Current DesignLintReport does not match the reconciliation report SHA-256"
            )

        identities_match = (
            result.current_project_id == report.project_id
            and result.current_status == report.status
            and result.current_native_status == report.native_status
            and result.current_native_summary == report.native_summary
            and result.current_project_manifest_sha256 == report.project_manifest_sha256
            and result.current_policy_path == report.policy_path
            and result.current_policy_sha256 == report.policy_sha256
            and dict(result.current_source_hashes) == dict(report.source_hashes)
            and result.current_netlist_sha256 == report.netlist_sha256
            and result.current_catalog_sha256
            == (report.rule_catalog.sha256 if report.rule_catalog is not None else None)
            and result.current_rule_overrides
            == tuple(sorted(report.rule_overrides, key=lambda item: item.rule_id))
            and result.current_stale_ignores
            == tuple(
                sorted(report.stale_ignores, key=lambda item: (item.rule_id, item.fingerprint))
            )
            and result.current_findings == ordered_design_lint_findings(report)
            and result.current_issues == report.issues
        )
        if not identities_match:
            raise ValueError(
                "Current DesignLintReport source and policy identities do not match reconciliation"
            )

        for change in result.evidence_changes:
            if (
                design_lint_report_evidence_sha256(report, change.report_field)
                != change.current_sha256
            ):
                raise ValueError(
                    "Current DesignLintReport evidence digest does not match reconciliation "
                    f"field {change.report_field}"
                )
        return self
