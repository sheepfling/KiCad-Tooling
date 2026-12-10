"""Register MCP design-lint inspection, reconciliation, and catalog tools."""

from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import Literal

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_workflow as workflow
from . import mcp_workflow_design_lint as catalog_workflow
from . import mcp_workflow_pcb_export_lint as pcb_export_workflow
from .design_lint_reconciliation_models import DesignLintReconciliationReport
from .design_lint_reconciliation_readback_models import DesignLintReconciliationReadback
from .design_lint_report_models import DesignLintReport
from .design_lint_rule_models import DesignLintRuleCatalog
from .design_lint_rule_types import DesignLintTheme
from .mcp_server_guardrails import service_operation
from .pcb_gerber_x2_review_models import PcbGerberX2ReviewReport


def register_design_lint_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
) -> None:
    """Bind read-only design-lint review and catalog operations."""

    def inspect_design_lint(project_id: str, native_summary: str) -> DesignLintReport:
        """Run deterministic schematic/PCB review against a source-bound native summary.

        Findings include repeated connector pins, unconnected supply/return pins,
        protocol hints, named return patterns and complementary-pair review,
        opt-in schematic geometry localization, project-mapped schematic checks,
        PCB decoupling placement, PCB track-width screens, and authored
        differential-pair native DRC rule coverage. Geometry and width evidence
        bind to exact board source, native KiCad version/image, and probe digest.
        Schematic geometry reports unsupported coverage; its current KiCad
        version scope is 10.0.6. I2C coverage binds declared responder pins and
        strap nets to the native netlist; dynamic or incomplete maps remain
        visible coverage gaps. The report includes each rule's predicate,
        evidence boundary, limitations, and synthetic fault/control regressions.
        Findings are review hints, never requirements or approval.
        `native_summary` is a repository-relative generated artifact.
        """
        with service_operation(operation):
            return workflow.inspect_design_lint(root, project_id, native_summary)

    server.tool(annotations=read_only)(inspect_design_lint)

    def reconcile_design_lint(
        project_id: str,
        native_summary: str,
        baseline_report_json: str,
    ) -> DesignLintReconciliationReport:
        """Compare saved lint with current evidence without suppressing findings.

        `baseline_report_json` is a prior `DesignLintReport` serialized as JSON.
        Both old and current findings, including ignored and rule-off findings,
        remain in the result. A finding no longer reported is a reviewable
        transition; the shared workflow caps baseline input at 10 MiB.
        """
        with service_operation(operation):
            return workflow.reconcile_design_lint(
                root,
                project_id,
                native_summary,
                baseline_report_json,
            )

    server.tool(annotations=read_only)(reconcile_design_lint)

    def reconcile_design_lint_with_current_report(
        project_id: str,
        native_summary: str,
        baseline_report_json: str,
    ) -> DesignLintReconciliationReadback:
        """Return reconciliation with the exact current typed report.

        This read-only variant performs one inspection and validates the current
        report SHA-256, source and policy identities, and changed-field digests
        against the returned report. The existing compact reconciliation tool
        remains available for clients that do not need the full report.
        """
        with service_operation(operation):
            return workflow.reconcile_design_lint_with_current_report(
                root,
                project_id,
                native_summary,
                baseline_report_json,
            )

    server.tool(annotations=read_only)(reconcile_design_lint_with_current_report)

    def list_design_lint_rules(
        theme: DesignLintTheme | None = None,
        status: Literal["active", "prototype", "retired"] | None = None,
        maturity: Literal["synthetic_validated", "cohort_candidate", "field_validated"]
        | None = None,
        default_mode: Literal["review", "block", "off"] | None = None,
        rule_id: str | None = None,
        rule_id_prefix: str | None = None,
    ) -> DesignLintRuleCatalog:
        """List lint rules by theme, status, maturity, mode, or ID."""
        with service_operation(operation):
            return catalog_workflow.list_design_lint_rules(
                theme, status, maturity, default_mode, rule_id, rule_id_prefix
            )

    server.tool(annotations=read_only)(list_design_lint_rules)

    def inspect_pcb_export_connectivity(
        project_id: str,
        export_receipt: str | None = None,
        electrical_receipt: str | None = None,
    ) -> PcbGerberX2ReviewReport:
        """Review source-bound PCB Gerber, plated drills, and IPC-D-356 contacts.

        Each of five PCB export rules uses its project-configured review/block/off
        mode and exact finding ignores. All default off. Enabled rules require
        current release and electrical receipts; incomplete evidence is BLOCKED.
        Findings are review evidence, not fabrication or electrical approval.
        Receipt paths are repository-relative.
        """
        with service_operation(operation):
            return pcb_export_workflow.inspect_pcb_export_connectivity(
                root,
                project_id,
                export_receipt,
                electrical_receipt,
            )

    server.tool(annotations=read_only)(inspect_pcb_export_connectivity)
