"""Review return-net splits across similar but distinct connector symbols."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import lint_report
from tests.design_lint_fixtures.connector_footprint_named_return_divergence import (
    named_return_divergence_netlist,
    three_peer_named_return_divergence_netlist,
)

RULE_ID = "connector.footprint_named_return_assignment_divergence"
pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_split_across_footprint_peers_is_reviewed_by_default() -> None:
    report = lint_report(named_return_divergence_netlist())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence["assignments"] == (
        "J1.1=RETURN_DOMAIN_A",
        "J2.1=RETURN_DOMAIN_B",
    )
    assert finding.evidence["pin_function"] == ("GND",)
    assert finding.evidence["pin_electrical_type"] == ("passive",)
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert "return-domain or isolation boundaries" in finding.message
    assert "does not prove the nets should be joined" in finding.message

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.named_return_different_assignment_pin_group_count == 1
    assert alias.named_return_divergence_finding_count == 1


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_returns_and_ineligible_peer_splits_are_controls() -> None:
    controls = (
        named_return_divergence_netlist(
            assignments=(("RETURN_COMMON", "RETURN_COMMON"), ("DATA_A", "DATA_B"))
        ),
        named_return_divergence_netlist(pin_function="Pin_1"),
        named_return_divergence_netlist(pin_function="AUX_DETECT"),
        named_return_divergence_netlist(electrical_type="input"),
        named_return_divergence_netlist(
            assignments=((None, "RETURN_DOMAIN_B"), ("PORT_A", "PORT_B"))
        ),
        named_return_divergence_netlist(incomplete_inventory=True),
        named_return_divergence_netlist(missing_metadata_pin="J2.1"),
        named_return_divergence_netlist(dnp=("J2",)),
        named_return_divergence_netlist(part_id="SYNTHETIC-RETURN-001"),
        named_return_divergence_netlist(ambiguous_pin="J1.1"),
    )

    for index, source in enumerate(controls):
        assert RULE_ID not in {item.rule_id for item in lint_report(source).findings}, index


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_split_remains_a_review_clue_with_a_common_anchor() -> None:
    source = named_return_divergence_netlist(
        assignments=(("RETURN_DOMAIN_A", "RETURN_DOMAIN_B"), ("COMMON_PORT", "COMMON_PORT"))
    )
    report = lint_report(source)
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert finding.evidence["common_anchor_pin_numbers"] == ("2",)
    assert finding.evidence["assignments"] == (
        "J1.1=RETURN_DOMAIN_A",
        "J2.1=RETURN_DOMAIN_B",
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_three_peer_named_return_split_retains_common_anchor_review() -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project requests review of three connector return domains.",
            ),
        )
    )
    fault = lint_report(three_peer_named_return_divergence_netlist(split_returns=True), policy)
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].evidence["assignments"] == (
        "J1.1=RETURN_DOMAIN_A",
        "J2.1=RETURN_DOMAIN_B",
        "J3.1=RETURN_DOMAIN_C",
    )
    assert findings[0].evidence["common_anchor_pin_numbers"] == ("2",)

    control = lint_report(three_peer_named_return_divergence_netlist(split_returns=False), policy)
    assert not any(item.rule_id == RULE_ID for item in control.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_split_obeys_review_block_and_exact_ignore_policy() -> None:
    source = named_return_divergence_netlist()
    review_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project opts into return-domain peer review.",
            ),
        )
    )
    reviewed = lint_report(source, review_policy)
    finding = next(item for item in reviewed.findings if item.rule_id == RULE_ID)
    blocked = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project gates unresolved return-domain peer splits.",
                ),
            )
        ),
    )
    ignored = lint_report(
        source,
        DesignLintPolicy(
            rules=review_policy.rules,
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic project reviewed the intentional isolated returns.",
                ),
            ),
        ),
    )
    off = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic baseline leaves return-domain peer review disabled.",
                ),
            )
        ),
    )

    assert reviewed.status == "REVIEW"
    assert finding.disposition == "OPEN"
    assert blocked.status == "FAIL"
    assert ignored.status == off.status
    off_finding = next(item for item in off.findings if item.rule_id == RULE_ID)
    assert off_finding.mode == "off"
    assert off_finding.disposition == "RULE_OFF"
    assert next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == (
        "IGNORED"
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_split_evidence_is_stable_under_mapping_order() -> None:
    source = named_return_divergence_netlist()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
        }
    )
    first = next(item for item in lint_report(source).findings if item.rule_id == RULE_ID)
    second = next(item for item in lint_report(reordered).findings if item.rule_id == RULE_ID)

    assert (first.fingerprint, first.evidence, first.message) == (
        second.fingerprint,
        second.evidence,
        second.message,
    )
