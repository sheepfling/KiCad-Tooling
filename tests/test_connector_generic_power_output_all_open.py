"""Opt-in review for generic power-output pins open across exact-part peers."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_comparison_scope_types import ConnectorComparisonScope
from kicad_tooling.hwrepo.connector_peer_generic_power_output_all_open import (
    ConnectorGenericPowerOutputAllOpenEvidence,
    connector_generic_power_output_all_open_candidates,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_open_part_id_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]

RULE_ID = "connector.generic_peer_power_output_all_open"


def _fault():
    return generic_open_part_id_peer_netlist(target_pin_type="power_out")


def _review_policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project reviews generic connector power-output pins",
            ),
        )
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_generic_power_output_open_everywhere_is_an_opt_in_review_candidate() -> None:
    observed = _fault()

    (candidate,) = connector_generic_power_output_all_open_candidates(observed)
    assert candidate.rule_id == RULE_ID
    assert candidate.evidence["pin_number"] == ("2",)
    assert candidate.evidence["pin_function"] == ("Pin_2",)
    assert candidate.evidence["pin_electrical_type"] == ("power_out",)
    assert candidate.evidence["peer_identity_basis"] == ("part_id",)
    assert candidate.evidence["peer_identity"] == ("SYNTHETIC-GENERIC-POWER-OUTPUT-001",)
    assert candidate.evidence["J1.2"] == ()
    assert candidate.evidence["J4.2"] == ()
    assert candidate.evidence["shared_anchor_contacts"] == ("J1.1 / J2.1 / J3.1 / J4.1 -> +5V",)
    assert "do not identify a required net" in candidate.message

    default_report = evaluate("synthetic-generic-power-output", coach(observed), DesignLintPolicy())
    default = next(item for item in default_report.findings if item.rule_id == RULE_ID)
    assert default.mode == "off"
    assert default.disposition == "RULE_OFF"

    review_report = evaluate("synthetic-generic-power-output", coach(observed), _review_policy())
    review = next(item for item in review_report.findings if item.rule_id == RULE_ID)
    assert review.mode == "review"
    assert review.disposition == "OPEN"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "mutation",
    (
        "target-connected",
        "no-common-anchor",
        "no-part-id",
        "dnp-collapses-symbol-group",
        "named-function",
        "mismatched-pin-type",
    ),
)
def test_ineligible_or_connected_peer_groups_stay_quiet(mutation: str) -> None:
    observed = _fault()
    if mutation == "target-connected":
        nets = dict(observed.nets)
        nets["VBUS"] = ("J1.2", "J2.2", "J3.2", "J4.2")
        observed = observed.model_copy(update={"nets": nets})
    elif mutation == "no-common-anchor":
        observed = observed.model_copy(
            update={
                "nets": {
                    f"PORT_{reference}": (f"{reference}.1",)
                    for reference in ("J1", "J2", "J3", "J4")
                }
            }
        )
    elif mutation == "no-part-id":
        observed = observed.model_copy(
            update={
                "components": {
                    reference: component.model_copy(update={"part_id": None})
                    for reference, component in observed.components.items()
                }
            }
        )
    elif mutation == "dnp-collapses-symbol-group":
        observed = observed.model_copy(update={"dnp_components": ("J3", "J4")})
    elif mutation == "named-function":
        observed = observed.model_copy(
            update={"pin_functions": {**observed.pin_functions, "J2.2": "VBUS_OUT"}}
        )
    else:
        observed = observed.model_copy(
            update={
                "pin_electrical_types": {
                    **observed.pin_electrical_types,
                    "J2.2": "passive",
                }
            }
        )

    assert connector_generic_power_output_all_open_candidates(observed) == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_evidence_rejects_a_stale_target_assignment_snapshot() -> None:
    observed = _fault()
    (candidate,) = connector_generic_power_output_all_open_candidates(observed)
    stale = observed.model_copy(update={"nets": {**observed.nets, "VBUS": ("J1.2", "J2.2")}})

    with pytest.raises(ValueError, match="current all-open peer group"):
        ConnectorGenericPowerOutputAllOpenEvidence(
            observed=stale,
            declared_references=(),
            peer_assignment_groups=None,
            group=candidate.source_evidence.group,
            shared_anchors=candidate.source_evidence.shared_anchors,
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_evidence_and_fingerprint_are_stable_under_mapping_order() -> None:
    observed = _fault()
    reordered = observed.model_copy(
        update={
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "components": dict(reversed(tuple(observed.components.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )
    left = connector_generic_power_output_all_open_candidates(observed)
    right = connector_generic_power_output_all_open_candidates(reordered)

    assert tuple((item.subject, item.evidence) for item in left) == tuple(
        (item.subject, item.evidence) for item in right
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_matched_peer_groups_partition_the_all_open_comparison() -> None:
    observed = _fault()
    scopes = {
        "J1": ConnectorComparisonScope("source-a", "Synthetic reviewed interface map"),
        "J3": ConnectorComparisonScope("source-a", "Synthetic reviewed interface map"),
        "J2": ConnectorComparisonScope("source-b", "Synthetic reviewed interface map"),
        "J4": ConnectorComparisonScope("source-b", "Synthetic reviewed interface map"),
    }

    candidates = connector_generic_power_output_all_open_candidates(
        observed,
        peer_assignment_groups=scopes,
    )
    reordered = connector_generic_power_output_all_open_candidates(
        observed,
        peer_assignment_groups=dict(reversed(tuple(scopes.items()))),
    )

    assert len(candidates) == 2

    def projection(items):
        return {item.evidence["peer_assignment_group"][0]: item.evidence for item in items}

    by_group = projection(candidates)
    assert projection(reordered) == by_group
    assert by_group["source-a"]["shared_anchor_contacts"] == ("J1.1 / J3.1 -> +5V",)
    assert by_group["source-b"]["shared_anchor_contacts"] == ("J2.1 / J4.1 -> +5V",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_off_block_and_exact_ignore_modes_are_respected() -> None:
    observed = _fault()
    off_report = evaluate("synthetic-generic-power-output", coach(observed), DesignLintPolicy())
    off = next(item for item in off_report.findings if item.rule_id == RULE_ID)
    assert off.disposition == "RULE_OFF"

    block_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="block",
                reason="Synthetic project checks explicit policy override behavior",
            ),
        )
    )
    blocked = evaluate("synthetic-generic-power-output", coach(observed), block_policy)
    finding = next(item for item in blocked.findings if item.rule_id == RULE_ID)
    assert finding.mode == "block"
    assert finding.disposition == "OPEN"

    ignore_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project opts in before recording an exact ignore",
            ),
        ),
        ignores=(
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=off.fingerprint,
                reason="Synthetic project reviewed this exact connector peer cue",
            ),
        ),
    )
    ignored = evaluate("synthetic-generic-power-output", coach(observed), ignore_policy)
    finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert finding.disposition == "IGNORED"
