"""Saved PCB pair and signal-path findings replay their retained DRC reports."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import cast

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_pcb_requirement_candidates import (
    pcb_requirement_coverage_candidates,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_pcb_drc_rule_coverage_evidence import (
    PcbDrcRuleCoverageEvidence,
    pcb_drc_rule_coverage_evidence_from_report,
)
from kicad_tooling.hwrepo.design_lint_report_pcb_drc_rule_coverage_validation import (
    validate_pcb_drc_rule_coverage_findings,
)
from kicad_tooling.hwrepo.pcb_drc_models import (
    PcbDifferentialPairRuleCoverageEntry,
    PcbDifferentialPairRuleCoverageReport,
    PcbDrcConstraintCoverage,
    PcbSignalPathRuleCoverageReport,
)
from kicad_tooling.hwrepo.pcb_drc_source_evidence import source_inventory_sha256
from tests.design_lint_fixtures.pcb_signal_path import design_lint_report

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_PAIR_RULE = "pcb.differential_pair_rule_coverage"
_SIGNAL_RULE = "pcb.signal_path_rule_coverage"
_RULE_IDS = {_PAIR_RULE, _SIGNAL_RULE}


def _pair_coverage(source_report: DesignLintReport) -> PcbDifferentialPairRuleCoverageReport:
    source_hashes = dict(source_report.source_hashes)
    project_path = "hardware/synthetic-paths.kicad_pro"
    rules_path = "hardware/synthetic-paths.kicad_dru"
    board_path = "hardware/synthetic-paths.kicad_pcb"
    native = source_report.pcb_signal_path_rules
    entry = PcbDifferentialPairRuleCoverageEntry(
        id="synthetic-pair",
        basis="Synthetic reviewed pair requirement",
        positive_net="SYNTH_DP",
        negative_net="SYNTH_DN",
        pair_selector="SYNTH_D",
        status="INCOMPLETE",
        constraints=(
            PcbDrcConstraintCoverage(
                constraint="track_width",
                status="MISSING",
                issue="No matching native rule",
            ),
        ),
    )
    return PcbDifferentialPairRuleCoverageReport(
        status="INCOMPLETE",
        mode="review",
        map_sha256=hashlib.sha256(b"synthetic pair map").hexdigest(),
        source_inventory_sha256=source_inventory_sha256(source_hashes),
        project_path=project_path,
        project_sha256=source_hashes[project_path],
        rules_path=rules_path,
        rules_sha256=source_hashes[rules_path],
        board_path=board_path,
        board_sha256=source_hashes[board_path],
        native_summary_path=native.native_summary_path,
        native_summary_sha256=native.native_summary_sha256,
        native_drc_path=native.native_drc_path,
        native_drc_sha256=native.native_drc_sha256,
        kicad_version=native.kicad_version,
        image=native.image,
        entries=(entry,),
    )


def _findings(coverage: PcbDrcRuleCoverageEvidence) -> tuple[DesignLintFinding, ...]:
    candidates = pcb_requirement_coverage_candidates(
        pcb_differential_pair_coverage=coverage.differential_pair,
        pcb_signal_path_coverage=coverage.signal_path,
    )
    return tuple(
        DesignLintFinding(
            rule_id=candidate.rule_id,
            fingerprint=candidate_fingerprint(candidate),
            subject=candidate.subject,
            message=candidate.message,
            evidence=candidate.evidence,
            mode="review",
            disposition="OPEN",
        )
        for candidate in candidates
    )


def _report() -> DesignLintReport:
    base = design_lint_report(fault=True)
    pair = _pair_coverage(base)
    coverage = PcbDrcRuleCoverageEvidence(
        differential_pair=pair,
        signal_path=base.pcb_signal_path_rules,
    )
    values = base.model_dump(mode="python")
    values["pcb_differential_pair_rules"] = pair
    values["findings"] = _findings(coverage)
    return DesignLintReport.model_validate(values)


def _alter_finding(
    finding: DesignLintFinding,
    change: Callable[[dict[str, object]], None],
) -> DesignLintFinding:
    values = finding.model_dump()
    change(values)
    return DesignLintFinding.model_validate(values)


def test_schema_60_replays_pair_and_signal_path_findings_from_saved_reports() -> None:
    report = _report()
    restored = DesignLintReport.model_validate_json(report.model_dump_json())

    assert restored == report
    assert {finding.rule_id for finding in restored.findings} == _RULE_IDS


@pytest.mark.parametrize("rule_id", sorted(_RULE_IDS))
@pytest.mark.parametrize("field", ["subject", "message", "evidence", "fingerprint"])
def test_schema_60_rejects_changed_pair_or_signal_path_projection(
    rule_id: str,
    field: str,
) -> None:
    report = _report()
    target = next(item for item in report.findings if item.rule_id == rule_id)

    def change(values: dict[str, object]) -> None:
        if field in {"subject", "message"}:
            values[field] = "altered saved finding"
        elif field == "fingerprint":
            values[field] = "a" * 64
        else:
            evidence = cast(dict[str, object], values["evidence"])
            evidence[next(iter(evidence))] = ("altered saved evidence",)
            values["evidence"] = evidence

    altered = tuple(
        _alter_finding(item, change) if item is target else item for item in report.findings
    )
    tampered = report.model_copy(update={"findings": altered})
    with pytest.raises(ValidationError, match="PCB DRC requirement findings"):
        DesignLintReport.model_validate_json(tampered.model_dump_json())


@pytest.mark.parametrize("rule_id", sorted(_RULE_IDS))
def test_schema_60_rejects_a_missing_pair_or_signal_path_candidate(rule_id: str) -> None:
    report = _report()
    retained = tuple(item for item in report.findings if item.rule_id != rule_id)
    tampered = report.model_copy(update={"findings": retained})

    with pytest.raises(ValidationError, match="PCB DRC requirement findings"):
        DesignLintReport.model_validate_json(tampered.model_dump_json())


def test_schema_59_and_incomplete_reports_keep_legacy_replay_behavior() -> None:
    report = _report()
    coverage = pcb_drc_rule_coverage_evidence_from_report(report)
    finding = report.findings[0]
    altered = _alter_finding(finding, lambda values: values.update(subject="legacy subject"))

    validate_pcb_drc_rule_coverage_findings(
        findings=(altered,),
        complete=True,
        schema_version="59",
        coverage=coverage,
    )
    validate_pcb_drc_rule_coverage_findings(
        findings=(),
        complete=False,
        schema_version="60",
        coverage=coverage,
    )


def test_empty_drc_requirement_reports_replay_no_findings() -> None:
    coverage = PcbDrcRuleCoverageEvidence(
        differential_pair=PcbDifferentialPairRuleCoverageReport(),
        signal_path=PcbSignalPathRuleCoverageReport(),
    )
    validate_pcb_drc_rule_coverage_findings(
        findings=(),
        complete=True,
        schema_version="60",
        coverage=coverage,
    )
