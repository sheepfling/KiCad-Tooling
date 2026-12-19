"""Retain exact expired ignores when comparing dated lint reports."""

import pytest

from kicad_tooling.hwrepo.design_lint import (
    candidates,
    evaluate,
    fingerprint,
    reconcile_design_lint_reports,
    reconciliation_text,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_expired_ignore_and_review_date_are_retained() -> None:
    observed = i2c_netlist(pullups=())
    candidate = next(
        item for item in candidates(observed) if item.rule_id == "bus.i2c_missing_pullup"
    )
    ignore = DesignLintIgnore(
        rule_id=candidate.rule_id,
        fingerprint=fingerprint(candidate),
        reason="Synthetic temporary exception",
        valid_through="2026-12-18",
    )
    source = coach(observed).model_copy(
        update={
            "project_id": "synthetic-expiry",
            "source_hashes": {"synthetic.kicad_sch": "a" * 64},
        }
    )
    before = evaluate(
        "synthetic-expiry", source, DesignLintPolicy(review_date="2026-12-18", ignores=(ignore,))
    )
    after = evaluate(
        "synthetic-expiry", source, DesignLintPolicy(review_date="2026-12-19", ignores=(ignore,))
    )
    result = reconcile_design_lint_reports(before, after)
    assert result.baseline_expired_ignores == ()
    assert result.current_expired_ignores == (ignore,)
    assert (result.baseline_review_date, result.current_review_date) == ("2026-12-18", "2026-12-19")
    assert f"Expired current ignore: {ignore.rule_id} ({ignore.fingerprint}" in reconciliation_text(
        result
    )
