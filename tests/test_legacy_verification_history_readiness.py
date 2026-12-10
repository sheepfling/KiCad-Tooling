"""Older history schemas must not reconstruct readiness issue-code deltas."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.verification_history import compare_verification_history
from kicad_tooling.hwrepo.verification_history_html import render_verification_history
from kicad_tooling.hwrepo.verification_history_models import VerificationHistoryReport
from tests.mcp_parity_support import parity_workspace
from tests.verification_history_support import verification_history_fixtures

pytestmark = [pytest.mark.template_checkout, pytest.mark.evidence_lint]


@pytest.mark.parametrize("schema_version", ("1", "2", "3", "4"))
def test_legacy_schema_does_not_reconstruct_readiness_issue_code_deltas(
    tmp_path: Path,
    schema_version: str,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    report = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        output=Path("build/verification-history/legacy-readiness"),
    )
    payload = json.loads(report.model_dump_json())
    payload["schema_version"] = schema_version
    if schema_version in {"1", "2"}:
        payload.pop("release_approval_change")
    else:
        payload["release_approval_change"].pop("comparison_available", None)
    if schema_version in {"1", "2", "3"}:
        payload.pop("artifact_comparison_available")
    readiness_change = payload["readiness_change"]
    readiness_change["change"] = "CHANGED"
    readiness_change.pop("comparison_available")
    readiness_change.pop("added_issue_codes")
    readiness_change.pop("removed_issue_codes")
    for side, issue_code in (("before", "R-OLD"), ("after", "R-NEW")):
        readiness_change[side].update(
            {
                "receipt": f"build/readiness/{side}/readiness.json",
                "receipt_sha256": "a" * 64,
                "status": "PASS",
                "integrity": "CURRENT",
                "source_stable": True,
                "artifact_enumeration_complete": True,
                "evidence_references_match": True,
                "report_artifact_digests_match": True,
                "issue_codes": [issue_code],
            }
        )

    legacy = VerificationHistoryReport.model_validate_json(json.dumps(payload))
    assert legacy.readiness_change.comparison_available is False
    assert legacy.readiness_change.added_issue_codes == ()
    assert legacy.readiness_change.removed_issue_codes == ()

    html = render_verification_history(root, legacy)
    assert (
        f"Issue-code comparison was not recorded in verification-history schema {schema_version}; "
        "historical deltas are not reconstructed."
    ) in html
    assert "Policy issue codes: R-OLD" in html
    assert "Policy issue codes: R-NEW" in html
    assert "Added issue codes:" not in html
    assert "Resolved issue codes:" not in html
