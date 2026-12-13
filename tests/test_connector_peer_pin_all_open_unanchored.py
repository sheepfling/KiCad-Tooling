"""Focused regressions for unanchored all-open generic connector peers."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_comparison_scope_types import ConnectorComparisonScope
from kicad_tooling.hwrepo.connector_peer_pin_all_open_unanchored import (
    unanchored_all_open_generic_connector_peer_pin_candidates,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_connector_unanchored_all_open_candidate_evidence import (
    UNANCHORED_ALL_OPEN_RULE_ID,
    UnanchoredAllOpenPeerPinCandidate,
)
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_peer_pin_all_open import generic_open_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]
RULE_ID = UNANCHORED_ALL_OPEN_RULE_ID


def _review_policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="connector.peer_pin_assignment_divergence",
                mode="off",
                reason="Synthetic regression isolates the all-open contact prompt",
            ),
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic fixture explicitly reviews unanchored generic peer contacts",
            ),
        )
    )


def _unanchored_fault():
    return generic_open_peer_netlist(anchor_nets=("PORT_A", "PORT_B", "PORT_C"))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_all_open_generic_peer_is_an_opt_in_review() -> None:
    source = _unanchored_fault()

    default = evaluate("synthetic-unanchored-peer-open", coach(source), DesignLintPolicy())
    off_finding = next(item for item in default.findings if item.rule_id == RULE_ID)
    assert off_finding.disposition == "RULE_OFF"
    assert default.connector_peer_pin_coverage is not None
    assert default.connector_peer_pin_coverage.generic_peer_pin_all_open_finding_count == 1

    report = evaluate("synthetic-unanchored-peer-open", coach(source), _review_policy())
    (finding,) = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert report.status == "REVIEW"
    assert finding.subject == (
        "Lint:PassiveGenericPort pin 2: generic peer contact is open everywhere without a shared anchor"
    )
    assert {"J1.2", "J2.2", "J3.2"} <= set(finding.evidence)
    assert finding.evidence["peer_assignment_context"] == (
        "1: J1.1 -> PORT_A; J2.1 -> PORT_B; J3.1 -> PORT_C",
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_shared_anchor_is_left_to_the_existing_all_open_rule() -> None:
    source = generic_open_peer_netlist()

    candidates = unanchored_all_open_generic_connector_peer_pin_candidates(source)

    assert candidates == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_assigned_target_pin_is_a_valid_control() -> None:
    source = generic_open_peer_netlist(
        references=("J1", "J2"),
        open_pin_assignments=False,
        anchor_nets=("PORT_A", "PORT_B"),
    )

    assert unanchored_all_open_generic_connector_peer_pin_candidates(source) == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_distinct_reviewed_peer_groups_are_not_compared() -> None:
    source = _unanchored_fault()
    groups = {
        "J1": ConnectorComparisonScope("port-a", "Reviewed connector A"),
        "J2": ConnectorComparisonScope("port-b", "Reviewed connector B"),
        "J3": ConnectorComparisonScope("port-c", "Reviewed connector C"),
    }

    assert (
        unanchored_all_open_generic_connector_peer_pin_candidates(
            source,
            peer_assignment_groups=groups,
        )
        == ()
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_population_and_metadata_controls_stay_quiet() -> None:
    source = _unanchored_fault()
    dnp = source.model_copy(update={"dnp_components": ("J3",)})
    all_dnp = source.model_copy(update={"dnp_components": ("J1", "J2", "J3")})
    mismatched_function = source.model_copy(
        update={"pin_functions": {**source.pin_functions, "J2.2": "Pin_9"}}
    )
    mismatched_type = source.model_copy(
        update={"pin_electrical_types": {**source.pin_electrical_types, "J2.2": "input"}}
    )
    incomplete_inventory = source.model_copy(
        update={"component_pin_numbers": {**source.component_pin_numbers, "J3": ("1",)}}
    )

    (remaining_peers,) = unanchored_all_open_generic_connector_peer_pin_candidates(dnp)
    assert {"J1.2", "J2.2"} <= set(remaining_peers.evidence)
    for control in (all_dnp, mismatched_function, mismatched_type, incomplete_inventory):
        assert unanchored_all_open_generic_connector_peer_pin_candidates(control) == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_policy_supports_block_off_and_exact_ignore() -> None:
    source = _unanchored_fault()
    candidate = unanchored_all_open_generic_connector_peer_pin_candidates(source)[0]
    blocked = evaluate(
        "synthetic-unanchored-peer-block",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.peer_pin_assignment_divergence",
                    mode="off",
                    reason="Synthetic regression isolates the all-open contact policy",
                ),
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project tests reviewed policy promotion",
                ),
            )
        ),
    )
    ignored = evaluate(
        "synthetic-unanchored-peer-ignore",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.peer_pin_assignment_divergence",
                    mode="off",
                    reason="Synthetic regression isolates the all-open contact policy",
                ),
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic project reviews the port family",
                ),
            ),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=fingerprint(candidate),
                    reason="Synthetic fixture records an exact reviewed intentional-open decision",
                ),
            ),
        ),
    )

    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_evidence_rejects_a_target_pin_that_becomes_assigned() -> None:
    (candidate,) = unanchored_all_open_generic_connector_peer_pin_candidates(_unanchored_fault())
    assert isinstance(candidate, UnanchoredAllOpenPeerPinCandidate)
    source = candidate.source_evidence
    changed = source.observed.model_copy(
        update={"nets": {**source.observed.nets, "NEW_NATIVE_NET": ("J1.2",)}}
    )

    with pytest.raises(ValueError, match="remain open"):
        replace(source, observed=changed)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_order_and_fingerprint_ignore_input_mapping_order() -> None:
    source = _unanchored_fault()
    reversed_source = source.model_copy(
        update={
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
        }
    )

    first = unanchored_all_open_generic_connector_peer_pin_candidates(source)
    second = unanchored_all_open_generic_connector_peer_pin_candidates(reversed_source)

    assert tuple(fingerprint(item) for item in first) == tuple(fingerprint(item) for item in second)
    assert tuple(item.evidence for item in first) == tuple(item.evidence for item in second)
