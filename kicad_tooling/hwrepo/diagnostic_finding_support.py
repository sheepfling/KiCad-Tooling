"""Shared deterministic formatting and guidance for diagnostic reports."""

from __future__ import annotations

import shlex
from collections.abc import Sequence
from pathlib import Path

from ..platforms import is_windows_host
from .diagnostics_models import DiagnosticFinding, DiagnosticReport
from .layout import workflow_guide

IMPORT_GUIDE = "docs/workflow/IMPORT_WORKFLOW.md"
CHECKS_GUIDE = "docs/workflow/CHECKS_AND_CI.md"
FIRST_BOARD_GUIDE = "docs/workflow/FIRST_BOARD.md"
BOM_GUIDE = "docs/workflow/BOM_POLICY.md"


def quote_argument(value: str, windows: bool | None = None) -> str:
    """Use a copyable argument for the host shell (PowerShell or POSIX)."""
    use_windows = is_windows_host() if windows is None else windows
    if use_windows:
        return "'" + value.replace("'", "''") + "'"
    return shlex.quote(value)


def finding(
    severity: str, code: str, location: str, observed: str, action: str, guide: str
) -> DiagnosticFinding:
    return DiagnosticFinding.model_validate(
        {
            "severity": severity,
            "code": code,
            "location": location,
            "observed": observed,
            "action": action,
            "guide": guide,
        }
    )


def report(
    project_id: str,
    scope: str,
    findings: Sequence[DiagnosticFinding],
    next_command: str,
    follow_up_command: str | None = None,
    root: Path | None = None,
) -> DiagnosticReport:
    if root is not None:
        try:
            findings = [
                row.model_copy(update={"guide": workflow_guide(root, row.guide)})
                for row in findings
            ]
        except (OSError, ValueError):
            # Discovery diagnostics must remain readable when the adapter itself is invalid.
            pass
    return DiagnosticReport.model_validate(
        {
            "project_id": project_id,
            "scope": scope,
            "status": "NEEDS_WORK"
            if any(row.severity == "BLOCKING" for row in findings)
            else "PASS",
            "findings": tuple(findings),
            "next_command": next_command,
            "follow_up_command": follow_up_command,
        }
    )
