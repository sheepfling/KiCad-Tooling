"""Build an identity-checked reconciliation readback without rescanning."""

from __future__ import annotations

from .design_lint_reconciliation import reconcile_design_lint_reports
from .design_lint_reconciliation_models import DesignLintReconciliationReport
from .design_lint_reconciliation_readback_models import DesignLintReconciliationReadback
from .design_lint_report_models import DesignLintReport


def build_design_lint_reconciliation_readback(
    baseline: DesignLintReport,
    current: DesignLintReport,
) -> DesignLintReconciliationReadback:
    """Pair the comparison with the exact report object used to create it."""
    reconciliation: DesignLintReconciliationReport = reconcile_design_lint_reports(
        baseline, current
    )
    return DesignLintReconciliationReadback(
        reconciliation=reconciliation,
        current_report=current,
    )
