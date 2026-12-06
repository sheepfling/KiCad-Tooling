"""Coverage prompts for mapped regulators without a passive-topology decision."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate, fingerprint
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist
from tests.test_regulator_required_passives import topology_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]

RULE_ID = "power.regulator_passive_topology_map_coverage_missing"


def _report(
    *,
    passive_map=None,
    fault: str | None = None,
    digest: str = "a" * 64,
    mode: str | None = None,
    ignored_fingerprint: str | None = None,
):
    observed = regulator_netlist(fault=fault)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-regulator-passive-coverage",
        observed=observed,
        netlist_sha256=digest,
    )
    overrides = (
        ()
        if mode is None
        else (
            DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Synthetic coverage review"),
        )
    )
    ignores = (
        ()
        if ignored_fingerprint is None
        else (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=ignored_fingerprint,
                reason="Synthetic explicit no-discrete-passive disposition",
            ),
        )
    )
    return evaluate(
        "synthetic-regulator-passive-coverage",
        coach,
        DesignLintPolicy(
            regulator_feedback_map=regulator_feedback_map(),
            regulator_passive_topology_map=passive_map,
            rules=overrides,
            ignores=ignores,
        ),
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_complete_feedback_map_without_passive_decision_is_reviewed() -> None:
    report = _report()
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert finding.subject == "U1: regulator passive-map coverage is missing"
    assert finding.mode == "review"
    assert finding.evidence["feedback_requirement_id"] == ("main-rail",)
    assert finding.evidence["passive_topology_map_sha256"] == ("missing",)
    assert finding.evidence["native_netlist_sha256"] == ("a" * 64,)
    assert len(finding.evidence["feedback_requirement_sha256"][0]) == 64
    assert "does not infer that any passive is required" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_passive_topology_map_covers_feedback_requirement() -> None:
    report = _report(passive_map=topology_map())

    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_incomplete_feedback_evidence_does_not_trigger_coverage_prompt() -> None:
    report = _report(fault="wrong-output-net")

    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_fingerprint_binds_feedback_and_native_source() -> None:
    baseline = next(item for item in _report().findings if item.rule_id == RULE_ID)
    changed_source = next(
        item for item in _report(digest="b" * 64).findings if item.rule_id == RULE_ID
    )

    assert baseline.fingerprint != changed_source.fingerprint
    assert baseline.fingerprint == next(
        item.fingerprint for item in _report().findings if item.rule_id == RULE_ID
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_can_promote_or_disable_the_coverage_prompt() -> None:
    blocked = next(item for item in _report(mode="block").findings if item.rule_id == RULE_ID)
    disabled = next(item for item in _report(mode="off").findings if item.rule_id == RULE_ID)

    assert blocked.mode == "block"
    assert blocked.disposition == "OPEN"
    assert disabled.mode == "off"
    assert disabled.disposition == "RULE_OFF"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_ignore_only_applies_to_the_current_feedback_and_netlist_evidence() -> None:
    open_finding = next(item for item in _report().findings if item.rule_id == RULE_ID)
    ignored = next(
        item
        for item in _report(ignored_fingerprint=fingerprint(open_finding)).findings
        if item.rule_id == RULE_ID
    )
    changed = next(
        item
        for item in _report(digest="b" * 64, ignored_fingerprint=fingerprint(open_finding)).findings
        if item.rule_id == RULE_ID
    )

    assert ignored.disposition == "IGNORED"
    assert changed.disposition == "OPEN"
    assert changed.fingerprint != open_finding.fingerprint
