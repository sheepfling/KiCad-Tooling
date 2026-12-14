"""Review partial generic connector power-output opens without an anchor."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_comparison_scope_types import ConnectorComparisonScope
from kicad_tooling.hwrepo.connector_peer_generic_power_output_open_outlier import (
    connector_generic_power_output_open_outlier_candidates,
)
from kicad_tooling.hwrepo.connector_peer_generic_power_output_open_outlier_unanchored import (
    ConnectorGenericPowerOutputOpenOutlierUnanchoredEvidence,
    connector_generic_power_output_open_outlier_unanchored_candidates,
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

RULE_ID = "connector.generic_peer_power_output_open_outlier_unanchored"


def _fault():
    return generic_partial_open_part_id_peer_netlist(
        target_pin_type="power_out",
        anchor_nets=(),
    )


def _policy(mode: str = "review") -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason="Synthetic project reviews unanchored partial power-output peers",
            ),
        )
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_partial_open_unanchored_power_output_peers_emit_default_off_review_cue() -> None:
    observed = _fault()
    (candidate,) = connector_generic_power_output_open_outlier_unanchored_candidates(observed)

    assert candidate.rule_id == RULE_ID
    assert candidate.evidence["pin_number"] == ("2",)
    assert candidate.evidence["pin_electrical_type"] == ("power_out",)
    assert candidate.evidence["assigned_net"] == ("VBUS",)
    assert candidate.evidence["assigned_peer_pins"] == ("J1.2", "J2.2", "J3.2")
    assert candidate.evidence["open_peer_pins"] == ("J4.2",)
    assert candidate.evidence["shared_anchor_contacts"] == ()
    assert candidate.evidence["comparison_anchor"] == ("none",)
    assert "complements the per-pin open-power review" in candidate.message

    default = evaluate(
        "synthetic-unanchored-partial-power-output", coach(observed), DesignLintPolicy()
    )
    finding = next(item for item in default.findings if item.rule_id == RULE_ID)
    assert (finding.mode, finding.disposition) == ("off", "RULE_OFF")

    reviewed = evaluate("synthetic-unanchored-partial-power-output", coach(observed), _policy())
    finding = next(item for item in reviewed.findings if item.rule_id == RULE_ID)
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "case",
    (
        "all-open",
        "all-assigned",
        "split-assigned-nets",
        "anchored",
        "missing-part-id",
        "dnp-open-peer",
        "named-function",
        "wrong-electrical-type",
        "multiple-nets-on-contact",
        "scopes-separate-peers",
    ),
)
def test_unanchored_partial_open_output_peer_controls_are_quiet(case: str) -> None:
    observed = _fault()
    scopes = None
    if case == "all-open":
        observed = generic_open_part_id_peer_netlist(
            target_pin_type="power_out",
            anchor_nets=(),
        ).model_copy(update={"nets": {}})
    elif case == "all-assigned":
        observed = generic_partial_open_part_id_peer_netlist(
            assigned_references=("J1", "J2", "J3", "J4"),
            target_pin_type="power_out",
            anchor_nets=(),
        )
    elif case == "split-assigned-nets":
        observed = observed.model_copy(
            update={"nets": {"VBUS": ("J1.2", "J2.2"), "VCC": ("J3.2",)}}
        )
    elif case == "anchored":
        observed = observed.model_copy(
            update={"nets": {**observed.nets, "+5V": ("J1.1", "J2.1", "J3.1", "J4.1")}}
        )
        assert len(connector_generic_power_output_open_outlier_candidates(observed)) == 1
    elif case == "missing-part-id":
        observed = observed.model_copy(
            update={
                "components": {
                    reference: component.model_copy(update={"part_id": None})
                    for reference, component in observed.components.items()
                }
            }
        )
    elif case == "dnp-open-peer":
        observed = observed.model_copy(update={"dnp_components": ("J4",)})
    elif case == "named-function":
        observed = observed.model_copy(
            update={"pin_functions": {**observed.pin_functions, "J2.2": "VOUT"}}
        )
    elif case == "wrong-electrical-type":
        observed = observed.model_copy(
            update={
                "pin_electrical_types": {
                    **observed.pin_electrical_types,
                    **{f"J{index}.2": "power_in" for index in range(1, 5)},
                }
            }
        )
    elif case == "multiple-nets-on-contact":
        observed = observed.model_copy(update={"nets": {**observed.nets, "+5V": ("J1.2",)}})
    else:
        scopes = {
            reference: ConnectorComparisonScope(reference, "Synthetic separate interface")
            for reference in ("J1", "J2", "J3", "J4")
        }

    assert (
        connector_generic_power_output_open_outlier_unanchored_candidates(
            observed,
            peer_assignment_groups=scopes,
        )
        == ()
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_stale_source_evidence_that_gains_a_shared_anchor_is_rejected() -> None:
    observed = _fault()
    (candidate,) = connector_generic_power_output_open_outlier_unanchored_candidates(observed)
    anchored = observed.model_copy(
        update={"nets": {**observed.nets, "+5V": ("J1.1", "J2.1", "J3.1", "J4.1")}}
    )

    with pytest.raises(ValueError, match="no shared anchor"):
        ConnectorGenericPowerOutputOpenOutlierUnanchoredEvidence(
            observed=anchored,
            declared_references=(),
            peer_assignment_groups=None,
            group=candidate.source_evidence.group,
            shared_anchors=(),
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_evidence_and_fingerprint_are_stable_under_mapping_order() -> None:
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

    left = connector_generic_power_output_open_outlier_unanchored_candidates(observed)
    right = connector_generic_power_output_open_outlier_unanchored_candidates(reordered)
    assert tuple((item.subject, item.evidence) for item in left) == tuple(
        (item.subject, item.evidence) for item in right
    )
    left_report = evaluate("synthetic-unanchored-partial-power-output", coach(observed), _policy())
    right_report = evaluate(
        "synthetic-unanchored-partial-power-output", coach(reordered), _policy()
    )
    left_finding = next(item for item in left_report.findings if item.rule_id == RULE_ID)
    right_finding = next(item for item in right_report.findings if item.rule_id == RULE_ID)
    assert left_finding.fingerprint == right_finding.fingerprint


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_block_and_exact_fingerprint_ignore_are_project_policy_choices() -> None:
    observed = _fault()
    report = evaluate(
        "synthetic-unanchored-partial-power-output", coach(observed), _policy("block")
    )
    blocked = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert (blocked.mode, blocked.disposition) == ("block", "OPEN")

    ignored = evaluate(
        "synthetic-unanchored-partial-power-output",
        coach(observed),
        _policy().model_copy(
            update={
                "ignores": (
                    DesignLintIgnore(
                        rule_id=RULE_ID,
                        fingerprint=blocked.fingerprint,
                        reason="Synthetic project reviewed this exact peer pattern",
                    ),
                )
            }
        ),
    )
    finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert finding.disposition == "IGNORED"
