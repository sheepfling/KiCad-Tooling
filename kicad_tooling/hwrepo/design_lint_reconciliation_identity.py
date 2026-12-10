"""Canonical identity and evidence digests for design-lint reconciliation."""

from __future__ import annotations

import hashlib
import json
import re

from .design_lint_finding_models import DesignLintFinding
from .design_lint_reconciliation_models import DesignLintReportEvidenceField
from .design_lint_report_models import DesignLintReport
from .model_primitives import RepositoryPath
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport


def normalize_per_run_pcb_geometry_snapshot_path(
    value: RepositoryPath | None,
) -> RepositoryPath | None:
    """Ignore only the generated run ID in a PCB geometry receipt path."""
    if value is None:
        return None
    return re.sub(
        r"build/design-lint/pcb-geometry-[0-9a-f]{12}",
        "build/design-lint/pcb-geometry-<run>",
        value,
    )


def same_pcb_component_inventory_evidence(
    baseline: PcbComponentInventoryCoverageReport,
    current: PcbComponentInventoryCoverageReport,
) -> bool:
    """Compare inventory evidence while ignoring its per-run receipt ID."""
    return normalize_per_run_pcb_geometry_snapshot_path(
        baseline.snapshot_path
    ) == normalize_per_run_pcb_geometry_snapshot_path(
        current.snapshot_path
    ) and baseline.model_dump(mode="json", exclude={"snapshot_path"}) == current.model_dump(
        mode="json", exclude={"snapshot_path"}
    )


def design_lint_report_sha256(report: DesignLintReport) -> str:
    """Hash the canonical JSON representation of a typed lint report."""
    payload = json.dumps(report.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def design_lint_report_evidence_sha256(
    report: DesignLintReport,
    report_field: DesignLintReportEvidenceField,
) -> str:
    """Hash one serialized report field using reconciliation's path semantics."""
    if report_field == "pcb_component_inventory":
        payload = report.pcb_component_inventory.model_dump(mode="json")
        payload["snapshot_path"] = normalize_per_run_pcb_geometry_snapshot_path(
            report.pcb_component_inventory.snapshot_path
        )
    else:
        payload = report.model_dump(mode="json", include={report_field})[report_field]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def ordered_design_lint_findings(report: DesignLintReport) -> tuple[DesignLintFinding, ...]:
    """Retain raw report findings even when duplicate keys prevent safe matching."""
    return tuple(
        sorted(
            report.findings,
            key=lambda item: (
                item.fingerprint,
                item.rule_id,
                item.subject,
                item.disposition,
                item.reason or "",
                json.dumps(item.model_dump(mode="json"), sort_keys=True, separators=(",", ":")),
            ),
        )
    )
