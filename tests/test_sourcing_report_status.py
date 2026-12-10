"""Saved sourcing status must replay from the retained catalog findings."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.policy_issue_models import PolicyIssue
from kicad_tooling.hwrepo.sourcing_models import SourcingSnapshotReport

pytestmark = pytest.mark.architecture


def _report(
    status: Literal["PASS", "FAIL"], issues: tuple[PolicyIssue, ...]
) -> SourcingSnapshotReport:
    return SourcingSnapshotReport(
        snapshot_id="snapshot-1",
        offers=1,
        status=status,
        issues=issues,
    )


def test_sourcing_pass_requires_no_retained_issues() -> None:
    issue = PolicyIssue(code="SOURCING_PART", location="offer-1", message="Unknown part")

    with pytest.raises(ValidationError, match="status must match whether issues were recorded"):
        _report("PASS", (issue,))


def test_sourcing_fail_requires_a_retained_issue() -> None:
    with pytest.raises(ValidationError, match="status must match whether issues were recorded"):
        _report("FAIL", ())


def test_sourcing_status_accepts_both_replayable_outcomes() -> None:
    issue = PolicyIssue(code="SOURCING_PART", location="offer-1", message="Unknown part")

    assert _report("PASS", ()).status == "PASS"
    assert _report("FAIL", (issue,)).issues == (issue,)
