"""Avoid duplicate named-power prompts when a peer review covers the same pin."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.connector_footprint_peer_support import (
    named_power_input_all_open_netlist,
    named_power_input_divergence_netlist,
)
from tests.design_lint_fixtures import coach

PEER_RULE_ID = "connector.footprint_named_power_input_open_outlier"
PIN_RULE_ID = "connector.unconnected_named_power_input"

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]


@pytest.mark.design_lint_rule(rule_id=PEER_RULE_ID)
@pytest.mark.design_lint_rule(rule_id=PIN_RULE_ID)
def test_peer_open_pin_finding_replaces_duplicate_single_pin_prompt() -> None:
    observed = named_power_input_divergence_netlist(
        target_assignments=("BIAS", None),
    )

    report = evaluate(
        "synthetic-named-power-peer-open",
        coach(observed),
        DesignLintPolicy(),
    )
    findings = tuple(
        finding for finding in report.findings if finding.rule_id in {PEER_RULE_ID, PIN_RULE_ID}
    )

    assert tuple(finding.rule_id for finding in findings) == (PEER_RULE_ID,)
    assert findings[0].evidence["open_pins"] == ("J2.2",)


@pytest.mark.design_lint_rule(rule_id="connector.footprint_named_power_input_all_open")
@pytest.mark.design_lint_rule(rule_id=PIN_RULE_ID)
def test_all_open_peer_finding_replaces_duplicate_single_pin_prompts() -> None:
    report = evaluate(
        "synthetic-named-power-all-open-peer",
        coach(named_power_input_all_open_netlist()),
        DesignLintPolicy(),
    )
    findings = tuple(
        finding
        for finding in report.findings
        if finding.rule_id
        in {
            "connector.footprint_named_power_input_all_open",
            PIN_RULE_ID,
        }
    )

    assert tuple(finding.rule_id for finding in findings) == (
        "connector.footprint_named_power_input_all_open",
    )
    assert findings[0].evidence["open_pins"] == ("J1.2", "J2.2")


@pytest.mark.design_lint_rule(rule_id=PEER_RULE_ID)
@pytest.mark.design_lint_rule(rule_id=PIN_RULE_ID)
def test_single_pin_prompt_remains_when_peer_evidence_is_ineligible() -> None:
    observed = named_power_input_divergence_netlist(
        target_assignments=("BIAS", None),
    )
    components = dict(observed.components)
    components["J1"] = components["J1"].model_copy(
        update={"footprint": "Synthetic:UnrelatedConnector"}
    )
    observed = observed.model_copy(update={"components": components})

    report = evaluate(
        "synthetic-named-power-open-without-peer-evidence",
        coach(observed),
        DesignLintPolicy(),
    )
    peer_findings = tuple(finding for finding in report.findings if finding.rule_id == PEER_RULE_ID)
    pin_findings = tuple(finding for finding in report.findings if finding.rule_id == PIN_RULE_ID)

    assert peer_findings == ()
    assert len(pin_findings) == 1
    assert pin_findings[0].evidence["J2.2"] == ()
