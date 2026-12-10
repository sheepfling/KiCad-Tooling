"""Typed MCP workflow adapter for PCB export connectivity review."""

from __future__ import annotations

from pathlib import Path

from .pcb_gerber_x2_review import inspect_pcb_export_connectivity as inspect
from .pcb_gerber_x2_review_models import PcbGerberX2ReviewReport, PcbGerberX2ReviewRequest


def inspect_pcb_export_connectivity(
    root: Path,
    project_id: str,
    export_receipt: str | None = None,
    electrical_receipt: str | None = None,
) -> PcbGerberX2ReviewReport:
    """Run the shared typed check for current, project-configured export rules."""
    request = PcbGerberX2ReviewRequest(
        project_id=project_id,
        export_receipt=export_receipt,
        electrical_receipt=electrical_receipt,
    )
    return inspect(root, request)
