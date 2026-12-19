"""Rule-off decisions retain their own reason when an exact ignore also exists."""

import pytest

from kicad_tooling.hwrepo.design_lint import candidates, evaluate, fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_rule_off_reason_takes_precedence_over_exact_ignore() -> None:
    observed = i2c_netlist(pullups=())
    candidate = next(
        item for item in candidates(observed) if item.rule_id == "bus.i2c_missing_pullup"
    )
    key = fingerprint(candidate)
    ignore = DesignLintIgnore(rule_id=candidate.rule_id, fingerprint=key, reason="Exact review")
    off = DesignLintRuleOverride(rule_id=candidate.rule_id, mode="off", reason="Project rule off")
    report = evaluate(
        "synthetic-policy", coach(observed), DesignLintPolicy(ignores=(ignore,), rules=(off,))
    )
    finding = next(item for item in report.findings if item.fingerprint == key)
    assert (finding.disposition, finding.reason) == ("RULE_OFF", "Project rule off")


def test_expired_rule_off_leaves_active_exact_ignore_reason() -> None:
    observed = i2c_netlist(pullups=())
    candidate = next(
        item for item in candidates(observed) if item.rule_id == "bus.i2c_missing_pullup"
    )
    key = fingerprint(candidate)
    ignore = DesignLintIgnore(rule_id=candidate.rule_id, fingerprint=key, reason="Exact review")
    off = DesignLintRuleOverride(
        rule_id=candidate.rule_id, mode="off", reason="Project rule off", valid_through="2026-12-18"
    )
    policy = DesignLintPolicy(review_date="2026-12-19", ignores=(ignore,), rules=(off,))
    finding = next(
        item
        for item in evaluate("synthetic-policy", coach(observed), policy).findings
        if item.fingerprint == key
    )
    assert (finding.disposition, finding.reason) == ("IGNORED", "Exact review")
