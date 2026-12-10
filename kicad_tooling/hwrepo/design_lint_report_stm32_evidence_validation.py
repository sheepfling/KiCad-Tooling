"""Aggregate report binding for STM32/CubeMX coverage evidence."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_stm32_candidate_evidence import RULE_ID
from .design_lint_stm32_candidates import stm32_candidates
from .model_primitives import Digest
from .source_state_models import PathDigestInventory
from .stm32_pin_map_evidence_identity import stm32_pin_map_coverage_row_identity_issue
from .stm32_pin_map_models import Stm32PinMapCoverageReport


@dataclass(frozen=True, slots=True)
class Stm32ReportEvidenceValidationInput:
    """STM32 coverage, report identity, and the finding rows to reconcile."""

    coverage: Stm32PinMapCoverageReport
    source_hashes: PathDigestInventory
    report_netlist_sha256: Digest | None
    findings: tuple[DesignLintFinding, ...]
    findings_complete: bool
    require_candidate_projection: bool


def validate_stm32_pin_map_source_identity(
    inputs: Stm32ReportEvidenceValidationInput,
) -> None:
    """Require scanned IOC and netlist identities to match the aggregate report."""
    coverage = inputs.coverage
    if coverage.status not in {"COMPLETE", "INCOMPLETE"}:
        return

    row_identity_issue = stm32_pin_map_coverage_row_identity_issue(coverage)
    if row_identity_issue is not None:
        raise ValueError(row_identity_issue)

    if coverage.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("STM32 pin-map coverage must use this report's native netlist")

    if coverage.map_sha256 is not None and not coverage.ioc_source_hashes:
        raise ValueError("Mapped STM32 pin-map coverage must retain its IOC source hashes")

    for source_path, source_sha256 in coverage.ioc_source_hashes.items():
        if inputs.source_hashes.get(source_path) != source_sha256:
            raise ValueError(
                "STM32 pin-map IOC source hashes must match this report's source inventory"
            )


def validate_stm32_pin_map_findings(inputs: Stm32ReportEvidenceValidationInput) -> None:
    """Replay the STM32 candidate projection for report schemas that require it."""
    if not inputs.require_candidate_projection or not inputs.findings_complete:
        return
    validate_report_candidate_projection(
        inputs.findings,
        stm32_candidates(inputs.coverage),
        {RULE_ID},
        "STM32 findings must match retained coverage sources",
    )
