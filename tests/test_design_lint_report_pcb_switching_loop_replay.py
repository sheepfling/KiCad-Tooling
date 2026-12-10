"""Saved PCB switching-loop findings replay their typed coverage projection."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_pcb_requirement_candidates import (
    pcb_requirement_coverage_candidates,
)
from kicad_tooling.hwrepo.design_lint_report_pcb_switching_loop_validation import (
    validate_pcb_switching_loop_findings,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import ReportSchemaVersion
from kicad_tooling.hwrepo.models import DesignLintReport, PcbSwitchingLoopCoverageReport
from tests.design_lint_fixtures.pcb_switching_loop_reports import (
    coverage as switching_loop_coverage,
)
from tests.design_lint_fixtures.pcb_switching_loop_reports import (
    design_lint_report,
)
from tests.design_lint_fixtures.pcb_switching_loop_routes import routed_mapping, routed_snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_RULE_ID = "pcb.switching_loop_geometry"


def _coverage() -> PcbSwitchingLoopCoverageReport:
    return switching_loop_coverage(routed_mapping(), routed_snapshot(branch=True))


def _findings(coverage: PcbSwitchingLoopCoverageReport) -> tuple[DesignLintFinding, ...]:
    candidates = pcb_requirement_coverage_candidates(pcb_switching_loop_coverage=coverage)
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


def _validate(
    coverage: PcbSwitchingLoopCoverageReport,
    findings: tuple[DesignLintFinding, ...],
    *,
    schema_version: ReportSchemaVersion = "60",
    complete: bool = True,
) -> None:
    validate_pcb_switching_loop_findings(
        findings=findings,
        complete=complete,
        schema_version=schema_version,
        pcb_switching_loop=coverage,
    )


def _alter_finding(
    finding: DesignLintFinding,
    change: Callable[[dict[str, object]], None],
) -> DesignLintFinding:
    fields = finding.model_dump()
    change(fields)
    return DesignLintFinding.model_validate(fields)


def test_schema_60_replays_the_saved_switching_loop_candidate_projection() -> None:
    coverage = _coverage()
    findings = _findings(coverage)

    assert coverage.status == "INCOMPLETE"
    assert {finding.rule_id for finding in findings} == {_RULE_ID}
    _validate(coverage, findings)


@pytest.mark.parametrize("field", ["subject", "message", "evidence", "fingerprint"])
def test_schema_60_rejects_changed_switching_loop_candidate_projection(field: str) -> None:
    coverage = _coverage()
    findings = _findings(coverage)
    target = findings[0]

    def change(fields: dict[str, object]) -> None:
        if field in {"subject", "message"}:
            fields[field] = "altered saved finding"
        elif field == "fingerprint":
            fields[field] = "a" * 64
        else:
            evidence = cast(dict[str, object], fields["evidence"])
            evidence[next(iter(evidence))] = ("altered saved evidence",)
            fields["evidence"] = evidence

    altered = tuple(_alter_finding(item, change) if item is target else item for item in findings)
    with pytest.raises(ValueError, match="PCB switching-loop findings"):
        _validate(coverage, altered)


def test_schema_60_rejects_a_missing_switching_loop_candidate() -> None:
    coverage = _coverage()
    findings = _findings(coverage)

    with pytest.raises(ValueError, match="PCB switching-loop findings"):
        _validate(coverage, findings[1:])


def test_schema_59_and_incomplete_reports_keep_legacy_replay_behavior() -> None:
    coverage = _coverage()
    findings = _findings(coverage)
    altered = _alter_finding(findings[0], lambda fields: fields.update(subject="legacy subject"))

    _validate(coverage, (altered,), schema_version="59")
    _validate(coverage, (), complete=False)


def test_empty_switching_loop_coverage_replays_no_findings() -> None:
    _validate(PcbSwitchingLoopCoverageReport(), ())


def test_schema_60_saved_report_round_trip_replays_switching_loop_projection() -> None:
    report = design_lint_report(ambiguous_route=True)

    assert report.schema_version == "60"
    restored = DesignLintReport.model_validate_json(report.model_dump_json())
    assert restored == report

    altered = report.findings[0].model_copy(update={"message": "altered saved message"})
    tampered = report.model_copy(update={"findings": (altered,)})
    with pytest.raises(ValidationError, match="PCB switching-loop findings"):
        DesignLintReport.model_validate_json(tampered.model_dump_json())
