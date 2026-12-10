"""Source-bound projection and report reconciliation for RC-filter findings."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_rc_filter_candidate_evidence import (
    RULE_ID,
    RcFilterCandidate,
    RcFilterEvidenceFields,
    RcFilterFindingEvidence,
    project_rc_filter_evidence,
)
from kicad_tooling.hwrepo.design_lint_rc_filter_candidates import rc_filter_candidates
from kicad_tooling.hwrepo.design_lint_report_rc_filter_validation import (
    validate_rc_filter_findings,
)
from kicad_tooling.hwrepo.rc_filter_models import RcFilterCoverageReport
from tests.design_lint_evidence_fixtures import rc_filter_coverage

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]

_NETLIST_HASH = "a" * 64


def _coverage() -> RcFilterCoverageReport:
    source = rc_filter_coverage(_NETLIST_HASH)
    entry = source.entries[0].model_copy(
        update={
            "resistance_ohms": 1_000,
            "capacitance_pf": 100_000,
            "calculated_corner_hz": 1_591.55,
            "target_minimum_corner_hz": 1_500,
            "target_maximum_corner_hz": 1_700,
            "nominal_resistance_range_ohms": (900, 1_100),
            "nominal_capacitance_range_pf": (90_000, 110_000),
            "pin_nets": {
                "R1.1": ("VIN",),
                "R1.2": ("VOUT",),
                "C1.1": ("VOUT",),
                "C1.2": ("GND",),
            },
            "unlisted_parallel_components": ("R2",),
        }
    )
    return source.model_copy(update={"entries": (entry,)})


def _finding(
    coverage: RcFilterCoverageReport,
    *,
    evidence: object | None = None,
) -> DesignLintFinding:
    candidate = RcFilterCandidate.from_source_evidence(
        RcFilterFindingEvidence(report=coverage, entry=coverage.entries[0]),
        subject="input-filter: mapped first-order RC network",
        message="Review the source-bound RC corner comparison.",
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


def _candidate_finding(coverage: RcFilterCoverageReport) -> DesignLintFinding:
    candidate = rc_filter_candidates(coverage)[0]
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint=candidate_fingerprint(candidate),
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
        mode="review",
        disposition="OPEN",
    )


def test_projection_preserves_authored_corner_and_component_value_evidence() -> None:
    coverage = _coverage()
    projection = project_rc_filter_evidence(
        RcFilterFindingEvidence(report=coverage, entry=coverage.entries[0])
    )

    assert set(RcFilterEvidenceFields.__annotations__) == set(projection.evidence)
    assert projection.evidence["nominal_resistance_ohms"] == ("1000 Ω",)
    assert projection.evidence["nominal_capacitance_pf"] == ("100000 pF",)
    assert projection.evidence["calculated_nominal_corner_hz"] == ("1591.55 Hz",)
    assert projection.evidence["target_corner_hz"] == ("1500–1700 Hz",)
    assert projection.evidence["nominal_resistance_range_ohms"] == ("900–1100 Ω",)
    assert projection.evidence["nominal_capacitance_range_pf"] == ("90000–110000 pF",)
    assert projection.evidence["unlisted_parallel_components"] == ("R2",)


def test_finding_source_requires_the_exact_report_entry_object() -> None:
    coverage = _coverage()
    equal_copy = coverage.entries[0].model_copy()

    assert equal_copy == coverage.entries[0]
    assert equal_copy is not coverage.entries[0]
    with pytest.raises(ValueError, match="exact entry from its source report"):
        RcFilterFindingEvidence(report=coverage, entry=equal_copy)


def test_complete_report_accepts_exact_projected_finding() -> None:
    coverage = _coverage()

    validate_rc_filter_findings(coverage, (_finding(coverage),), complete=True, schema_version="42")


def test_complete_report_rejects_altered_source_evidence() -> None:
    coverage = _coverage()
    finding = _finding(coverage)
    altered = dict(finding.evidence)
    altered["nominal_resistance_ohms"] = ("1200 Ω",)

    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_rc_filter_findings(
            coverage,
            (_finding(coverage, evidence=altered),),
            complete=True,
            schema_version="42",
        )


def test_complete_report_rejects_missing_and_duplicate_findings() -> None:
    coverage = _coverage()
    finding = _finding(coverage)

    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_rc_filter_findings(coverage, (), complete=True, schema_version="42")
    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_rc_filter_findings(
            coverage, (finding, finding), complete=True, schema_version="42"
        )


def test_complete_report_rejects_duplicate_source_profiles() -> None:
    coverage = _coverage()
    duplicate = coverage.entries[0].model_copy()
    duplicated_coverage = coverage.model_copy(update={"entries": (*coverage.entries, duplicate)})

    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_rc_filter_findings(duplicated_coverage, (), complete=True, schema_version="42")


def test_incomplete_finding_collection_does_not_claim_reconciliation() -> None:
    coverage = _coverage()

    validate_rc_filter_findings(coverage, (), complete=False, schema_version="43")


def test_other_rule_findings_do_not_change_rc_filter_reconciliation() -> None:
    coverage = _coverage()
    finding = _finding(coverage)
    unrelated = finding.model_copy(update={"rule_id": "signal.input_voltage_out_of_range"})

    validate_rc_filter_findings(coverage, (finding, unrelated), complete=True, schema_version="42")
    assert finding.rule_id == RULE_ID


def test_schema_43_replays_the_complete_rc_filter_candidate() -> None:
    coverage = _coverage()
    finding = _candidate_finding(coverage)

    validate_rc_filter_findings(coverage, (finding,), complete=True, schema_version="43")

    changed_findings = (
        finding.model_copy(update={"subject": "changed RC filter"}),
        finding.model_copy(update={"message": "Changed review guidance."}),
        finding.model_copy(update={"fingerprint": "c" * 64}),
        finding.model_copy(update={"evidence": {"profile": ("other",)}}),
    )
    for changed in changed_findings:
        with pytest.raises(ValueError, match="match source-bound coverage entries"):
            validate_rc_filter_findings(coverage, (changed,), complete=True, schema_version="43")
    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_rc_filter_findings(coverage, (), complete=True, schema_version="43")


def test_schema_43_keeps_rc_filter_profile_ids_unique() -> None:
    coverage = _coverage()
    duplicate = coverage.entries[0].model_copy(update={"resistance_ohms": 1_200})
    duplicated = coverage.model_copy(update={"entries": (coverage.entries[0], duplicate)})

    with pytest.raises(ValueError, match="match source-bound coverage entries"):
        validate_rc_filter_findings(duplicated, (), complete=True, schema_version="43")
