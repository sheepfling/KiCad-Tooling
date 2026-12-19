"""Saved PASS reports cannot hide unresolved policy decisions."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.catalog_lint]


@pytest.mark.parametrize("field", ("stale_ignores", "expired_ignores", "expired_rule_overrides"))
def test_passing_report_rejects_unresolved_policy(field: str) -> None:
    observed = i2c_netlist(pullups=("SDA", "SCL"))
    report = evaluate("synthetic-i2c-addresses", coach(observed), DesignLintPolicy())
    decision = (
        DesignLintRuleOverride(rule_id="bus.i2c_missing_pullup", mode="off", reason="Synthetic")
        if field == "expired_rule_overrides"
        else DesignLintIgnore(
            rule_id="bus.i2c_missing_pullup", fingerprint="a" * 64, reason="Synthetic"
        )
    )
    data = report.model_dump()
    data.update(status="PASS", findings=())
    data[field] = (decision.model_dump(),)
    with pytest.raises(ValueError, match="PASS.*unresolved policy decisions"):
        DesignLintReport.model_validate(data)


@pytest.mark.parametrize("day", (None, "2026-12-18", "2026-12-17"))
def test_expired_ignore_requires_a_later_review_date(day: str | None) -> None:
    report = evaluate(
        "synthetic-i2c-addresses", coach(i2c_netlist(pullups=("SDA", "SCL"))), DesignLintPolicy()
    )
    ignore = DesignLintIgnore(
        rule_id="bus.i2c_missing_pullup",
        fingerprint="a" * 64,
        reason="Synthetic",
        valid_through="2026-12-18",
    )
    data = report.model_dump()
    data.update(status="REVIEW", review_date=day, expired_ignores=(ignore.model_dump(),))
    with pytest.raises(ValueError, match="review date after its validity"):
        DesignLintReport.model_validate(data)


def test_expired_override_must_match_retained_decision() -> None:
    report = evaluate(
        "synthetic-i2c-addresses", coach(i2c_netlist(pullups=("SDA", "SCL"))), DesignLintPolicy()
    )
    override = DesignLintRuleOverride(
        rule_id="bus.i2c_missing_pullup",
        mode="off",
        reason="Synthetic",
        valid_through="2026-12-18",
    )
    data = report.model_dump()
    data.update(
        status="REVIEW",
        review_date="2026-12-19",
        expired_rule_overrides=(override.model_dump(),),
    )
    with pytest.raises(ValueError, match="match unique retained"):
        DesignLintReport.model_validate(data)
    data["rule_overrides"] = (override.model_dump(),)
    assert DesignLintReport.model_validate(data).expired_rule_overrides == (override,)
    data["expired_rule_overrides"] = ()
    with pytest.raises(ValueError, match="match unique retained"):
        DesignLintReport.model_validate(data)


def test_stale_ignore_cannot_name_a_retained_finding() -> None:
    report = evaluate("synthetic-i2c-addresses", coach(i2c_netlist(pullups=())), DesignLintPolicy())
    finding = next(item for item in report.findings if item.rule_id == "bus.i2c_missing_pullup")
    ignore = DesignLintIgnore(
        rule_id=finding.rule_id, fingerprint=finding.fingerprint, reason="Synthetic"
    )
    data = report.model_dump()
    data["stale_ignores"] = (ignore.model_dump(),)
    with pytest.raises(ValueError, match="absent from findings"):
        DesignLintReport.model_validate(data)


def test_saved_finding_must_match_active_override() -> None:
    source = coach(i2c_netlist(pullups=()))
    rule = DesignLintRuleOverride(rule_id="bus.i2c_missing_pullup", mode="off", reason="Synthetic")
    report = evaluate("synthetic-i2c-addresses", source, DesignLintPolicy(rules=(rule,)))
    finding = next(item for item in report.findings if item.rule_id == rule.rule_id)
    assert finding.disposition == "RULE_OFF"
    data = report.model_dump()
    data["findings"] = tuple(
        item | {"reason": "Different"} if item["fingerprint"] == finding.fingerprint else item
        for item in data["findings"]
    )
    with pytest.raises(ValueError, match="match the active rule override"):
        DesignLintReport.model_validate(data)
