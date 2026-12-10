"""Shared typed reports for reconciliation service and readback regressions."""

from __future__ import annotations

from typing import Literal

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshot,
    NetlistPinConnectivityState,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintFinding


def reconciliation_report(
    *,
    findings: tuple[DesignLintFinding, ...] = (),
    source_sha256: str = "a" * 64,
    netlist_sha256: str | None = "b" * 64,
    project_id: str = "synthetic-board",
    catalog: bool = True,
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"] = "REVIEW",
    rule_overrides: tuple[DesignLintRuleOverride, ...] = (),
    next_actions: tuple[str, ...] = (),
) -> DesignLintReport:
    """Create a minimal source-bound report with complete synthetic connectivity."""
    sources = {"schematic.kicad_sch": source_sha256} if source_sha256 else {}
    snapshot = (
        DesignLintConnectivitySnapshot(
            project_id=project_id,
            source_hashes=sources,
            netlist_sha256=netlist_sha256,
            kicad_version="10.0.5",
            toolchain_image="registry.example/kicad@sha256:" + "c" * 64,
            coverage="COMPLETE",
            pin_states={
                "J1.7": NetlistPinConnectivityState(net="RETURN_A", peers=("J2.7",)),
                "J2.7": NetlistPinConnectivityState(net="RETURN_A", peers=("J1.7",)),
            },
            pin_metadata={},
        )
        if sources and netlist_sha256 is not None
        else None
    )
    return DesignLintReport(
        status=status,
        project_id=project_id,
        source_hashes=sources,
        netlist_sha256=netlist_sha256,
        connectivity_snapshot=snapshot,
        rule_catalog=rule_catalog() if catalog else None,
        findings=findings,
        rule_overrides=rule_overrides,
        next_actions=next_actions,
    )
