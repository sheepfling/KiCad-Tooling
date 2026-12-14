"""Opt-in review for partially open generic connector power-output peers."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_comparison_scope_types import ConnectorComparisonScope
from kicad_tooling.hwrepo.connector_peer_generic_power_output_open_outlier import (
    ConnectorGenericPowerOutputOpenOutlierEvidence,
    connector_generic_power_output_open_outlier_candidates,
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
    generic_partial_open_part_id_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]

RULE_ID = "connector.generic_peer_power_output_open_outlier"


def _fault():
    return generic_partial_open_part_id_peer_netlist(target_pin_type="power_out")


def _policy(mode: str = "review") -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason="Synthetic project reviews generic power-output peer assignments",
            ),
        )
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_partial_open_generic_power_output_peers_emit_default_off_review_cue() -> None:
    observed = _fault()
    (candidate,) = connector_generic_power_output_open_outlier_candidates(observed)

    assert candidate.rule_id == RULE_ID
    assert candidate.evidence["pin_number"] == ("2",)
    assert candidate.evidence["pin_function"] == ("Pin_2",)
    assert candidate.evidence["pin_electrical_type"] == ("power_out",)
    assert candidate.evidence["peer_identity"] == ("SYNTHETIC-GENERIC-POWER-OUTPUT-001",)
    assert candidate.evidence["assigned_net"] == ("VBUS",)
    assert candidate.evidence["assigned_peer_pins"] == ("J1.2", "J2.2", "J3.2")
    assert candidate.evidence["open_peer_pins"] == ("J4.2",)
    assert candidate.evidence["shared_anchor_contacts"] == ("J1.1 / J2.1 / J3.1 / J4.1 -> +5V",)
    assert "does not establish that the open contact must be connected" in candidate.message

    default = evaluate("synthetic-partial-power-output", coach(observed), DesignLintPolicy())
    default_finding = next(item for item in default.findings if item.rule_id == RULE_ID)
    assert (default_finding.mode, default_finding.disposition) == ("off", "RULE_OFF")

    reviewed = evaluate("synthetic-partial-power-output", coach(observed), _policy())
    review_finding = next(item for item in reviewed.findings if item.rule_id == RULE_ID)
    assert (review_finding.mode, review_finding.disposition) == ("review", "OPEN")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "mutation",
    (
        "all-connected",
        "all-open",
        "split-assigned-nets",
        "no-common-anchor",
        "no-part-id",
        "dnp-removes-open-peer",
        "named-function",
        "input-pin-type",
        "multiple-nets-on-contact",
        "peer-scope-separates-open-contact",
    ),
)
def test_partial_open_rule_rejects_incomplete_or_ambiguous_peer_evidence(
    mutation: str,
) -> None:
    observed = _fault()
    scopes = None
    if mutation == "all-connected":
        observed = generic_partial_open_part_id_peer_netlist(
            assigned_references=("J1", "J2", "J3", "J4"),
            target_pin_type="power_out",
        )
    elif mutation == "all-open":
        observed = generic_open_part_id_peer_netlist(target_pin_type="power_out")
    elif mutation == "split-assigned-nets":
        observed = observed.model_copy(
            update={
                "nets": {
                    **observed.nets,
                    "VBUS": ("J1.2", "J2.2"),
                    "VCC": ("J3.2",),
                }
            }
        )
    elif mutation == "no-common-anchor":
        observed = observed.model_copy(update={"nets": {"VBUS": ("J1.2", "J2.2", "J3.2")}})
    elif mutation == "no-part-id":
        observed = observed.model_copy(
            update={
                "components": {
                    reference: component.model_copy(update={"part_id": None})
                    for reference, component in observed.components.items()
                }
            }
        )
    elif mutation == "dnp-removes-open-peer":
        observed = observed.model_copy(update={"dnp_components": ("J4",)})
    elif mutation == "named-function":
        observed = observed.model_copy(
            update={"pin_functions": {**observed.pin_functions, "J2.2": "VOUT"}}
        )
    elif mutation == "input-pin-type":
        observed = observed.model_copy(
            update={
                "pin_electrical_types": {
                    **observed.pin_electrical_types,
                    **{f"J{index}.2": "power_in" for index in range(1, 5)},
                }
            }
        )
    elif mutation == "multiple-nets-on-contact":
        observed = observed.model_copy(
            update={"nets": {**observed.nets, "+5V": (*observed.nets["+5V"], "J1.2")}}
        )
    else:
        scopes = {
            "J1": ConnectorComparisonScope("wired", "synthetic-review"),
            "J2": ConnectorComparisonScope("wired", "synthetic-review"),
            "J3": ConnectorComparisonScope("wired", "synthetic-review"),
            "J4": ConnectorComparisonScope("isolated", "synthetic-review"),
        }

    assert (
        connector_generic_power_output_open_outlier_candidates(
            observed,
            peer_assignment_groups=scopes,
        )
        == ()
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_evidence_rejects_stale_assignment_snapshots() -> None:
    observed = _fault()
    (candidate,) = connector_generic_power_output_open_outlier_candidates(observed)
    stale = observed.model_copy(
        update={"nets": {**observed.nets, "VBUS": ("J1.2", "J2.2", "J3.2", "J4.2")}}
    )

    with pytest.raises(ValueError, match="current mixed-open peer group"):
        ConnectorGenericPowerOutputOpenOutlierEvidence(
            observed=stale,
            declared_references=(),
            peer_assignment_groups=None,
            group=candidate.source_evidence.group,
            shared_anchors=candidate.source_evidence.shared_anchors,
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_evidence_is_stable_under_mapping_order() -> None:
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

    left = connector_generic_power_output_open_outlier_candidates(observed)
    right = connector_generic_power_output_open_outlier_candidates(reordered)
    assert tuple((item.subject, item.evidence) for item in left) == tuple(
        (item.subject, item.evidence) for item in right
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_block_and_exact_fingerprint_ignore_are_project_policy_choices() -> None:
    observed = _fault()
    report = evaluate("synthetic-partial-power-output", coach(observed), _policy("block"))
    blocked = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert (blocked.mode, blocked.disposition) == ("block", "OPEN")

    ignored_policy = _policy().model_copy(
        update={
            "ignores": (
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=blocked.fingerprint,
                    reason="Synthetic project reviewed this exact peer pattern",
                ),
            )
        }
    )
    ignored = evaluate("synthetic-partial-power-output", coach(observed), ignored_policy)
    finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert finding.disposition == "IGNORED"
