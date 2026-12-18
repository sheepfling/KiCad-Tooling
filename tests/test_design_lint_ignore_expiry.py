"""Deterministic review-date handling for exact lint ignores."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import candidates, evaluate, fingerprint, text_report
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.catalog_lint]


@pytest.mark.parametrize(
    ("review_date", "disposition", "expired", "status"),
    (
        ("2026-12-17", "IGNORED", False, "REVIEW"),
        ("2026-12-18", "IGNORED", False, "REVIEW"),
        ("2026-12-19", "OPEN", True, "FAIL"),
    ),
)
def test_expiring_ignore_reopens_blocking_finding(
    review_date: str, disposition: str, expired: bool, status: str
) -> None:
    netlist = i2c_netlist(pullups=())
    candidate = next(
        item for item in candidates(netlist) if item.rule_id == "bus.i2c_missing_pullup"
    )
    ignore = DesignLintIgnore(
        rule_id=candidate.rule_id,
        fingerprint=fingerprint(candidate),
        reason="Synthetic review",
        valid_through="2026-12-18",
    )
    policy = DesignLintPolicy(
        review_date=review_date,
        ignores=(ignore,),
        rules=(
            DesignLintRuleOverride(rule_id=candidate.rule_id, mode="block", reason="Synthetic"),
        ),
    )
    report = evaluate("synthetic-expiry", coach(netlist), policy)
    finding = next(item for item in report.findings if item.fingerprint == ignore.fingerprint)
    assert finding.disposition == disposition
    assert bool(report.expired_ignores) == expired
    assert report.status == status
    assert ("EXPIRED_IGNORE" in text_report(report)) == expired


@pytest.mark.parametrize("value", ("2026-02-30", "20261218", "not-a-date"))
def test_invalid_review_dates_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        DesignLintPolicy(review_date=value)
    with pytest.raises(ValidationError):
        DesignLintIgnore(
            rule_id="bus.i2c_missing_pullup",
            fingerprint="a" * 64,
            reason="Synthetic",
            valid_through=value,
        )


def test_expiring_ignore_requires_explicit_review_date() -> None:
    ignore = DesignLintIgnore(
        rule_id="bus.i2c_missing_pullup",
        fingerprint="a" * 64,
        reason="Synthetic",
        valid_through="2026-12-18",
    )
    with pytest.raises(ValidationError, match="explicit review date"):
        DesignLintPolicy(ignores=(ignore,))


@pytest.mark.parametrize(
    "day,mode,expired", (("2026-12-18", "off", False), ("2026-12-19", "block", True))
)
def test_expired_override_restores_catalog_mode(day: str, mode: str, expired: bool) -> None:
    netlist = i2c_netlist(pullups=())
    candidate = next(
        item for item in candidates(netlist) if item.rule_id == "bus.i2c_missing_pullup"
    )
    override = DesignLintRuleOverride(
        rule_id=candidate.rule_id, mode="off", reason="Temporary", valid_through="2026-12-18"
    )
    policy = DesignLintPolicy(review_date=day, rules=(override,))
    report = evaluate("synthetic-expiry", coach(netlist), policy)
    finding = next(item for item in report.findings if item.rule_id == candidate.rule_id)
    assert finding.mode == ("review" if expired else mode)
    assert report.expired_rule_overrides == ((override,) if expired else ())
    assert policy.effective_rules == (() if expired else (override,))


def test_expiring_override_requires_date() -> None:
    override = DesignLintRuleOverride(
        rule_id="bus.i2c_missing_pullup", mode="off", reason="Temporary", valid_through="2026-12-18"
    )
    with pytest.raises(ValidationError, match="explicit review date"):
        DesignLintPolicy(rules=(override,))
