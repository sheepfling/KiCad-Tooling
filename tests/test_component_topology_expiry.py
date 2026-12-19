"""Expired opt-in decisions must not keep a topology screen enabled."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.test_fuse_diode_bypass import fuse_diode_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize("day,enabled", (("2026-12-18", True), ("2026-12-19", False)))
def test_expired_opt_in_returns_to_catalog_default(day: str, enabled: bool) -> None:
    rule = "component.fuse_diode_bypass"
    decision = DesignLintRuleOverride(
        rule_id=rule, mode="block", reason="Temporary review", valid_through="2026-12-18"
    )
    policy = DesignLintPolicy(review_date=day, rules=(decision,))
    report = evaluate("synthetic-expiry", coach(fuse_diode_fixture()), policy)
    assert any(item.rule_id == rule for item in report.findings) == enabled
    assert report.expired_rule_overrides == (() if enabled else (decision,))
    assert report.status == ("FAIL" if enabled else "REVIEW")


@pytest.mark.parametrize("day,ignored", (("2026-12-18", True), ("2026-12-19", False)))
def test_expired_exact_ignore_reopens_a_blocked_topology(day: str, ignored: bool) -> None:
    from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore

    rule = "component.fuse_diode_bypass"
    decision = DesignLintRuleOverride(rule_id=rule, mode="block", reason="Reviewed requirement")
    observed = coach(fuse_diode_fixture())
    initial = evaluate("synthetic-expiry", observed, DesignLintPolicy(rules=(decision,)))
    (finding,) = (item for item in initial.findings if item.rule_id == rule)
    exception = DesignLintIgnore(
        rule_id=rule,
        fingerprint=finding.fingerprint,
        reason="Temporary",
        valid_through="2026-12-18",
    )
    policy = DesignLintPolicy(review_date=day, rules=(decision,), ignores=(exception,))
    report = evaluate("synthetic-expiry", observed, policy)
    (current,) = (item for item in report.findings if item.rule_id == rule)
    assert current.disposition == ("IGNORED" if ignored else "OPEN")
    assert report.expired_ignores == (() if ignored else (exception,))
    assert report.status == ("PASS" if ignored else "FAIL")
