"""Pytest regressions for project-configured design-lint policy."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate, fingerprint
from kicad_tooling.hwrepo.external_protection_models import ExternalProtectionCoverageReport
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.design_lint_fixtures import coach, multiconductor_connector, observed

pytestmark = pytest.mark.design_lint


@pytest.mark.connector_lint
@pytest.mark.return_path_lint
def test_rule_overrides_block_or_turn_off_with_reason() -> None:
    blocked = evaluate(
        "synthetic-ports",
        coach(observed()),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.repeated_pin_function",
                    mode="block",
                    reason="Port pin discrepancies require release review",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"

    off = evaluate(
        "synthetic-ports",
        coach(observed()),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.repeated_pin_function",
                    mode="off",
                    reason="This synthetic board uses independent port rails",
                ),
                DesignLintRuleOverride(
                    rule_id="net.numbered_returns",
                    mode="off",
                    reason="This synthetic board uses isolated returns",
                ),
            ),
        ),
    )
    assert off.status == "PASS"
    assert all(item.disposition == "RULE_OFF" for item in off.findings)
    assert all(item.reason for item in off.findings)


@pytest.mark.connector_lint
def test_connector_return_coverage_rule_can_be_configured() -> None:
    observed_connector = multiconductor_connector(return_named=False)
    blocked = evaluate(
        "synthetic-ports",
        coach(observed_connector),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.no_connected_return",
                    mode="block",
                    reason="Port pinout requires a signal return decision",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"

    ignored_by_rule = evaluate(
        "synthetic-ports",
        coach(observed_connector),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.no_connected_return",
                    mode="off",
                    reason="All ports use a reviewed isolated interface",
                ),
            ),
        ),
    )
    assert ignored_by_rule.status == "PASS"
    assert ignored_by_rule.findings[0].disposition == "RULE_OFF"


@pytest.mark.connector_lint
@pytest.mark.return_path_lint
def test_exact_ignore_suppresses_block_but_off_mode_keeps_precedence() -> None:
    native = coach(observed())
    baseline = evaluate("synthetic-ports", native, DesignLintPolicy())
    assert any(item.rule_id == "connector.repeated_pin_function" for item in baseline.findings)

    overrides = tuple(
        DesignLintRuleOverride(
            rule_id=rule_id,
            mode="block" if rule_id == "connector.repeated_pin_function" else "off",
            reason="Synthetic policy-state precedence case",
        )
        for rule_id in sorted({item.rule_id for item in baseline.findings})
    )
    ignores = tuple(
        DesignLintIgnore(
            rule_id=item.rule_id,
            fingerprint=fingerprint(item),
            reason="Reviewed exact synthetic finding",
        )
        for item in baseline.findings
    )

    ignored_block = evaluate(
        "synthetic-ports",
        native,
        DesignLintPolicy(rules=overrides, ignores=ignores),
    )

    assert ignored_block.status == "PASS"
    assert all(item.disposition != "OPEN" for item in ignored_block.findings)
    assert any(
        item.rule_id == "connector.repeated_pin_function"
        and item.mode == "block"
        and item.disposition == "IGNORED"
        for item in ignored_block.findings
    )

    disabled_with_ignore = evaluate(
        "synthetic-ports",
        native,
        DesignLintPolicy(
            rules=tuple(
                item.model_copy(update={"mode": "off"})
                if item.rule_id == "connector.repeated_pin_function"
                else item
                for item in overrides
            ),
            ignores=ignores,
        ),
    )

    assert disabled_with_ignore.status == "PASS"
    assert all(item.disposition != "OPEN" for item in disabled_with_ignore.findings)
    assert any(
        item.rule_id == "connector.repeated_pin_function"
        and item.mode == "off"
        and item.disposition == "RULE_OFF"
        for item in disabled_with_ignore.findings
    )


@pytest.mark.evidence_lint
def test_report_gating_blocked_evidence_outranks_open_block_finding() -> None:
    report = evaluate(
        "synthetic-ports",
        coach(observed()),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.repeated_pin_function",
                    mode="block",
                    reason="Synthetic blocking policy",
                ),
            )
        ),
        external_protection_coverage=ExternalProtectionCoverageReport(
            status="BLOCKED",
            issue="Synthetic source-bound evidence gap",
        ),
    )

    assert report.status == "BLOCKED"
    assert report.external_protection_coverage.status == "BLOCKED"
    assert any(
        item.rule_id == "connector.repeated_pin_function"
        and item.mode == "block"
        and item.disposition == "OPEN"
        for item in report.findings
    )


def test_invalid_or_duplicate_decisions_fail_schema() -> None:
    with pytest.raises(ValidationError):
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(rule_id="net.numbered_returns", mode="off", reason="first"),
                DesignLintRuleOverride(
                    rule_id="net.numbered_returns",
                    mode="block",
                    reason="second",
                ),
            )
        )

    with pytest.raises(ValidationError):
        DesignLintRuleOverride.model_validate(
            {"rule_id": "net.numbered_returns", "mode": "off", "reason": ""}
        )
