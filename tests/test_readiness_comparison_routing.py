"""Readiness issue-code availability stays bound to captured evidence."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.verification_history import compare_verification_history
from kicad_tooling.hwrepo.verification_history_html import render_verification_history
from kicad_tooling.hwrepo.verification_history_models import (
    HistoryReadiness,
    HistoryReadinessChange,
    VerificationHistoryReport,
    readiness_issue_code_comparison_blockers,
)
from kicad_tooling.hwrepo.verification_timeline import build_verification_timeline
from kicad_tooling.hwrepo.verification_timeline_html import render_verification_timeline
from kicad_tooling.hwrepo.verification_timeline_models import (
    TimelinePointSelection,
    VerificationTimelineReport,
)
from tests.mcp_parity_support import parity_workspace
from tests.verification_history_support import verification_history_fixtures

pytestmark = [pytest.mark.template_checkout, pytest.mark.evidence_lint]


def _current_readiness(receipt: str) -> HistoryReadiness:
    return HistoryReadiness(
        receipt=receipt,
        integrity="CURRENT",
        status="PASS",
        source_stable=True,
        artifact_enumeration_complete=True,
        evidence_references_match=True,
        report_artifact_digests_match=True,
    )


def _unavailable_current_readiness_change() -> HistoryReadinessChange:
    return HistoryReadinessChange(
        change="UNCHANGED",
        before=_current_readiness("build/readiness/before.json"),
        after=_current_readiness("build/readiness/after.json"),
        comparison_available=False,
    )


def _history_report(root: Path) -> VerificationHistoryReport:
    baseline, candidate, _, _ = verification_history_fixtures(root)
    return compare_verification_history(root, "controller", baseline, candidate)


def _timeline_report(root: Path) -> VerificationTimelineReport:
    baseline, candidate, _, _ = verification_history_fixtures(root)
    return build_verification_timeline(
        root,
        "controller",
        (
            TimelinePointSelection(
                label="before",
                overview=baseline.relative_to(root).as_posix(),
            ),
            TimelinePointSelection(
                label="after",
                overview=candidate.relative_to(root).as_posix(),
            ),
        ),
        output=Path("build/verification-timeline/readiness-routing"),
    )


def test_readiness_blockers_distinguish_missing_checks_from_failed_checks() -> None:
    current = _current_readiness("build/readiness/current.json")
    not_recorded = current.model_copy(update={"evidence_references_match": None})
    failed = current.model_copy(update={"evidence_references_match": False})

    assert readiness_issue_code_comparison_blockers(not_recorded, current) == (
        "CHECKS_NOT_RECORDED",
    )
    assert readiness_issue_code_comparison_blockers(failed, current) == ("CHECKS_NOT_SUCCESSFUL",)


def test_history_rejects_forged_availability_and_explains_legacy_schema(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    report = _history_report(root)
    forged = report.model_copy(update={"readiness_change": _unavailable_current_readiness_change()})

    with pytest.raises(ValidationError, match="comparison availability"):
        VerificationHistoryReport.model_validate_json(forged.model_dump_json())

    current_page = render_verification_history(root, report)
    assert "a readiness receipt is not selected" in current_page
    assert "evidence checks were not recorded" in current_page

    captured = HistoryReadiness(
        receipt="build/readiness/captured.json",
        integrity="CURRENT",
        status="PASS",
        source_stable=None,
        artifact_enumeration_complete=False,
        evidence_references_match=True,
        report_artifact_digests_match=True,
    )
    display_change = HistoryReadinessChange(
        change="UNCHANGED",
        before=captured,
        after=captured,
        comparison_available=False,
    )
    display = report.model_copy(update={"readiness_change": display_change})
    display_page = render_verification_history(root, display)
    assert "source stability: not recorded" in display_page
    assert "artifact enumeration complete: failed" in display_page

    legacy = report.model_copy(update={"schema_version": "4"})
    page = render_verification_history(root, legacy)
    assert "not recorded in verification-history schema 4" in page
    assert "until both readiness receipts match" not in page


def test_timeline_binds_availability_and_renders_each_check_state(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    report = _timeline_report(root)
    payload = report.model_dump(mode="json")
    unavailable_change = _unavailable_current_readiness_change()
    payload["points"][0]["readiness"] = unavailable_change.before.model_dump(mode="json")
    payload["points"][1]["readiness"] = unavailable_change.after.model_dump(mode="json")
    payload["transitions"][0]["readiness_change"] = unavailable_change.model_dump(mode="json")

    with pytest.raises(ValidationError, match="comparison availability"):
        VerificationTimelineReport.model_validate_json(json.dumps(payload))

    captured = HistoryReadiness(
        receipt="build/readiness/captured.json",
        integrity="CURRENT",
        source_stable=None,
        artifact_enumeration_complete=False,
        evidence_references_match=True,
        report_artifact_digests_match=True,
    )
    first = report.points[0].model_copy(update={"readiness": captured})
    rendered = render_verification_timeline(
        root,
        report.model_copy(update={"points": (first, *report.points[1:])}),
    )
    assert "source stability: not recorded" in rendered
    assert "artifact enumeration complete: failed" in rendered

    legacy_change = _unavailable_current_readiness_change()
    legacy_transition = report.transitions[0].model_copy(update={"readiness_change": legacy_change})
    legacy = report.model_copy(update={"schema_version": "3", "transitions": (legacy_transition,)})
    legacy_page = render_verification_timeline(root, legacy)
    assert "availability was not recorded in timeline schema 3" in legacy_page


@pytest.mark.parametrize("schema_version", ("1", "2", "3"))
def test_legacy_timeline_schemas_retain_issue_codes_without_reconstructing_deltas(
    tmp_path: Path,
    schema_version: str,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    payload = _timeline_report(root).model_dump(mode="json")
    payload["schema_version"] = schema_version
    before = payload["points"][0]["readiness"]
    before.update(
        {
            "receipt": "build/readiness/before.json",
            "integrity": "CURRENT",
            "status": "FAIL",
            "source_stable": True,
            "artifact_enumeration_complete": True,
            "evidence_references_match": True,
            "report_artifact_digests_match": True,
            "issue_codes": ["R-OLD"],
        }
    )
    after = payload["points"][1]["readiness"]
    after.update(
        {
            "receipt": "build/readiness/after.json",
            "integrity": "CURRENT",
            "status": "PASS",
            "source_stable": True,
            "artifact_enumeration_complete": True,
            "evidence_references_match": True,
            "report_artifact_digests_match": True,
            "issue_codes": ["R-NEW"],
        }
    )
    transition = payload["transitions"][0]
    readiness_change = transition["readiness_change"]
    readiness_change.update(
        {
            "change": "CHANGED",
            "before": dict(before),
            "after": dict(after),
        }
    )
    readiness_change.pop("comparison_available")
    readiness_change.pop("added_issue_codes")
    readiness_change.pop("removed_issue_codes")
    transition.pop("artifact_comparison_available")

    report = VerificationTimelineReport.model_validate_json(json.dumps(payload))
    retained = report.transitions[0].readiness_change
    assert retained.before.issue_codes == ("R-OLD",)
    assert retained.after.issue_codes == ("R-NEW",)
    assert retained.comparison_available is False
    assert not retained.added_issue_codes
    assert not retained.removed_issue_codes

    page = render_verification_timeline(root, report)
    assert "issue codes (retained): R-OLD" in page
    assert "issue codes (retained): R-NEW" in page
    assert f"availability was not recorded in timeline schema {schema_version}" in page
    assert "historical deltas are not reconstructed" in page
    assert "added issue codes:" not in page
    assert "removed issue codes:" not in page


def test_timeline_readiness_transition_must_match_adjacent_point_records(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    payload = _timeline_report(root).model_dump(mode="json")
    payload["transitions"][0]["readiness_change"]["before"]["receipt"] = (
        "build/readiness/unselected-before.json"
    )

    with pytest.raises(ValidationError, match="adjacent point records"):
        VerificationTimelineReport.model_validate_json(json.dumps(payload))
