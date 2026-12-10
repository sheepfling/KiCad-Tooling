"""Regress signal-divider finding source identity and report binding."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_signal_divider_validation import (
    validate_signal_divider_findings,
)
from kicad_tooling.hwrepo.design_lint_signal_divider_candidates import signal_divider_candidates
from kicad_tooling.hwrepo.design_lint_signal_divider_evidence import (
    SignalDividerCandidate,
    SignalDividerFindingEvidence,
)
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerCoverageEntry,
    SignalDividerCoverageReport,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


def _coverage() -> SignalDividerCoverageReport:
    entry = SignalDividerCoverageEntry(
        id="adc-divider",
        receiver_reference="U1",
        status="OUT_OF_RANGE",
        source_net="VCC",
        input_net="ADC_IN",
        reference_net="GND",
        nominal_resistance_ohms={"R1": 100_000, "R2": 10_000},
        maximum_tolerance_percent={"R1": 1.0, "R2": 1.0},
        tolerance_basis={"R1": "Synthetic resistor range", "R2": "Synthetic resistor range"},
        calculated_input_minimum_v=0.0,
        calculated_input_maximum_v=3.0,
        calculated_tolerance_input_minimum_v=0.0,
        calculated_tolerance_input_maximum_v=3.1,
        source_minimum_v=0.0,
        source_maximum_v=12.0,
        target_input_minimum_v=0.0,
        target_input_maximum_v=3.0,
        pin_nets={"R1.1": ("VCC",), "R1.2": ("ADC_IN",), "U1.1": ("ADC_IN",)},
        basis="Synthetic authored signal-divider requirement",
        issues=("Worst-case tolerance exceeds the target maximum",),
    )
    return SignalDividerCoverageReport(
        status="COMPLETE",
        netlist_sha256="a" * 64,
        entries=(entry,),
    )


def _finding(
    coverage: SignalDividerCoverageReport,
    *,
    evidence: object | None = None,
) -> DesignLintFinding:
    candidate = SignalDividerCandidate.from_source_evidence(
        SignalDividerFindingEvidence(report=coverage, entry=coverage.entries[0]),
        subject="U1: mapped signal-input divider",
        message="Review the exact source and input limits.",
    )
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint="b" * 64,
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence if evidence is None else evidence,
        mode="review",
        disposition="OPEN",
    )


def _candidate_finding(coverage: SignalDividerCoverageReport) -> DesignLintFinding:
    candidate = signal_divider_candidates(coverage)[0]
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint=candidate_fingerprint(candidate),
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
        mode="review",
        disposition="OPEN",
    )


def test_signal_divider_finding_evidence_requires_exact_source_row() -> None:
    coverage = _coverage()
    equal_copy = coverage.entries[0].model_copy()

    assert equal_copy == coverage.entries[0]
    assert equal_copy is not coverage.entries[0]
    with pytest.raises(ValueError, match="exact entry from its source report"):
        SignalDividerFindingEvidence(report=coverage, entry=equal_copy)


def test_signal_divider_report_reconciliation_checks_every_projected_field() -> None:
    coverage = _coverage()
    finding = _finding(coverage)

    validate_signal_divider_findings(coverage, (finding,), complete=True, schema_version="41")

    changed_evidence = dict(finding.evidence)
    changed_evidence["source_voltage_range_v"] = ("0–24 V",)
    changed = finding.model_copy(update={"evidence": changed_evidence})
    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_signal_divider_findings(coverage, (changed,), complete=True, schema_version="41")
    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_signal_divider_findings(coverage, (), complete=True, schema_version="41")
    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_signal_divider_findings(
            coverage, (finding, finding), complete=True, schema_version="41"
        )


def test_schema_42_replays_the_complete_signal_divider_candidate() -> None:
    coverage = _coverage()
    finding = _candidate_finding(coverage)

    validate_signal_divider_findings(coverage, (finding,), complete=True, schema_version="42")

    changed_findings = (
        finding.model_copy(update={"subject": "U2: different divider"}),
        finding.model_copy(update={"message": "Different review message."}),
        finding.model_copy(update={"fingerprint": "c" * 64}),
        finding.model_copy(update={"evidence": {"profile": ("other",)}}),
    )
    for changed in changed_findings:
        with pytest.raises(ValueError, match="match source-bound coverage entries"):
            validate_signal_divider_findings(
                coverage, (changed,), complete=True, schema_version="42"
            )
    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_signal_divider_findings(coverage, (), complete=True, schema_version="42")


def test_signal_divider_report_reconciliation_rejects_duplicate_source_ids() -> None:
    coverage = _coverage()
    duplicated = coverage.model_copy(update={"entries": (coverage.entries[0], coverage.entries[0])})

    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_signal_divider_findings(duplicated, (), complete=True, schema_version="41")
