"""Shared source owners and default basis for aggregate-status regressions."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.design_lint_report_status_models import ReportStatusBasis

REPOSITORY = Path(__file__).resolve().parents[1]
TOOLING = REPOSITORY / "kicad_tooling"
REPORT_OWNER = TOOLING / "hwrepo" / "design_lint_report_validation_model.py"
STATUS_OWNER = TOOLING / "hwrepo" / "design_lint_report_status_validation.py"
RESOLUTION_OWNER = TOOLING / "hwrepo" / "design_lint_report_status_resolution.py"
STATUS_EVIDENCE_OWNER = TOOLING / "hwrepo" / "design_lint_report_status_evidence.py"
POLICY_OWNER = TOOLING / "hwrepo" / "design_lint_report_status_policy.py"
STATUS_MODELS_OWNER = TOOLING / "hwrepo" / "design_lint_report_status_models.py"
EVALUATION_OWNER = TOOLING / "hwrepo" / "design_lint_evaluation_report.py"
EMPTY_STATUS_BASIS = ReportStatusBasis()
