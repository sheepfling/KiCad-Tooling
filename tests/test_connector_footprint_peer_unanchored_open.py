"""Review configurable open-contact clues across unanchored connector aliases."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import (
    FOOTPRINT_UNANCHORED_OPEN_RULE_ID as RULE_ID,
)
from tests.connector_footprint_peer_support import (
    lint_report,
    peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_partial_generic_open_peer_is_opt_in_review() -> None:
    source = peer_netlist(assignments=(("PORT_A", "PORT_B"), ("DATA", None)))

    default = lint_report(source)
    candidate = next(item for item in default.findings if item.rule_id == RULE_ID)
    assert candidate.mode == "off"
    assert candidate.disposition == "RULE_OFF"
    assert candidate.evidence["assignments"] == ("J1.2=DATA", "J2.2=<unassigned>")
    assert candidate.evidence["open_pins"] == ("J2.2",)
    assert candidate.evidence["common_anchor_pin_numbers"] == ()
    assert "no common assigned contact" in candidate.message
    coverage = default.connector_peer_pin_coverage
    assert coverage is not None
    assert coverage.footprint_alias_coverage.unanchored_open_peer_pin_group_count == 1
    assert coverage.footprint_alias_coverage.open_outlier_finding_count == 0

    review_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project chooses to review unanchored connector peer opens.",
            ),
        )
    )
    reviewed = lint_report(source, review_policy)
    reviewed_candidate = next(item for item in reviewed.findings if item.rule_id == RULE_ID)
    assert reviewed.status == "REVIEW"
    assert reviewed_candidate.mode == "review"
    assert reviewed_candidate.disposition == "OPEN"

    blocked = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project exercises an explicit block override.",
                ),
            )
        ),
    )
    assert blocked.status == "FAIL"
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).mode == "block"

    ignored = lint_report(
        source,
        DesignLintPolicy(
            rules=review_policy.rules,
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=candidate.fingerprint,
                    reason="Synthetic project records an intentional connector contact open.",
                ),
            ),
        ),
    )
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "source",
    (
        pytest.param(
            peer_netlist(assignments=(("PORT_A", "PORT_B"), ("DATA", "DATA"))),
            id="no-open-contact",
        ),
        pytest.param(
            peer_netlist(assignments=(("PORT_A", "PORT_B"), (None, None))),
            id="all-peers-open",
        ),
        pytest.param(
            peer_netlist(assignments=(("GND", "GND"), ("DATA", None))),
            id="anchored-open-belongs-to-existing-rule",
        ),
        pytest.param(
            peer_netlist(
                assignments=(("PORT_A", "PORT_B"), ("DATA", None)),
                functions=("Pin_1", "UART_RX"),
            ),
            id="meaningful-function",
        ),
        pytest.param(
            peer_netlist(assignments=(("PORT_A", "PORT_B"), ("DATA", None)), ambiguous_pin="J1.2"),
            id="ambiguous-assignment",
        ),
        pytest.param(
            peer_netlist(
                assignments=(("PORT_A", "PORT_B"), ("DATA", None)), part_id="SYNTHETIC-ID"
            ),
            id="part-id-uses-exact-part-checks",
        ),
        pytest.param(
            peer_netlist(
                assignments=(("PORT_A", "PORT_B"), ("DATA", None)), incomplete_inventory=True
            ),
            id="incomplete-inventory",
        ),
        pytest.param(
            peer_netlist(
                assignments=(("PORT_A", "PORT_B"), ("DATA", None)),
                missing_metadata_pin="J2.2",
            ),
            id="incomplete-native-metadata",
        ),
    ),
)
def test_unanchored_open_candidate_skips_valid_or_ambiguous_controls(
    source: NetlistContract,
) -> None:
    report = lint_report(source)

    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_open_fingerprint_is_stable_under_native_mapping_order() -> None:
    source = peer_netlist(assignments=(("PORT_A", "PORT_B"), ("DATA", None)))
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

    assert (second.fingerprint, second.evidence) == (first.fingerprint, first.evidence)
