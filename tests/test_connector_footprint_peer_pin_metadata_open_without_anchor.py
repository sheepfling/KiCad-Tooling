"""Low-confidence exact-part connector open-metadata review without an anchor."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_pin_metadata_open_part_id import (
    connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers,
)
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_pin_function_metadata_support import (
    metadata_peer_netlist as _source,
)
from tests.connector_footprint_peer_support import lint_report

RULE_ID = "connector.footprint_peer_pin_metadata_open_part_id_without_anchor"
ANCHORED_RULE_ID = "connector.footprint_peer_pin_metadata_open_part_id"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _fault() -> NetlistContract:
    return _source(
        generic_peer="J2",
        assignments=(("GND_A", "GND_B"), ("+5V", None)),
        named_functions=("VCC", "Pin_2"),
        target_types=("power_in", "passive"),
    )


def _findings(
    observed: NetlistContract,
    policy: DesignLintPolicy | None = None,
) -> tuple:
    return tuple(item for item in lint_report(observed, policy).findings if item.rule_id == RULE_ID)


def test_anchorless_exact_part_open_metadata_difference_is_an_opt_in_review() -> None:
    (disabled,) = _findings(_fault())
    (enabled,) = _findings(
        _fault(),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(rule_id=RULE_ID, mode="review", reason="Synthetic opt-in"),
            )
        ),
    )

    assert disabled.mode == "off"
    assert disabled.disposition == "RULE_OFF"
    assert enabled.mode == "review"
    assert enabled.subject == "Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2"
    assert enabled.evidence["part_id"] == ("SYNTHETIC-PART",)
    assert enabled.evidence["metadata_fields"] == ("function", "electrical_type")
    assert enabled.evidence["assignments"] == ("J1.2=+5V", "J2.2=<open>")
    assert enabled.evidence["open_references"] == ("J2",)
    assert enabled.evidence["common_anchor_pin_numbers"] == ()
    assert "lower-confidence" in enabled.message
    assert "do not establish that the open pin must be connected" in enabled.message
    assert not tuple(
        item
        for item in lint_report(
            _fault(),
            DesignLintPolicy(
                rules=(
                    DesignLintRuleOverride(
                        rule_id=RULE_ID, mode="review", reason="Synthetic opt-in"
                    ),
                )
            ),
        ).findings
        if item.rule_id == ANCHORED_RULE_ID
    )


@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(
            _source(
                generic_peer="none",
                assignments=(("GND_A", "GND_B"), ("+5V", None)),
                named_functions=("VCC", "VCC"),
                target_types=("power_in", "power_in"),
            ),
            id="matching-metadata",
        ),
        pytest.param(
            _source(
                generic_peer="J2",
                assignments=(("GND_A", "GND_B"), ("+5V", "+3V3")),
                named_functions=("VCC", "Pin_2"),
                target_types=("power_in", "passive"),
            ),
            id="split-target-assignments",
        ),
        pytest.param(
            _source(
                generic_peer="J2",
                assignments=(("GND_A", "GND_B"), (None, None)),
                named_functions=("VCC", "Pin_2"),
                target_types=("power_in", "passive"),
            ),
            id="all-open-target",
        ),
        pytest.param(_source(part_ids=(None, None)), id="missing-part-id"),
        pytest.param(_source(part_ids=("PART-A", "PART-B")), id="different-part-id"),
        pytest.param(_fault().model_copy(update={"dnp_components": ("J2",)}), id="dnp-peer"),
        pytest.param(_source(incomplete_inventory=True), id="incomplete-inventory"),
        pytest.param(_source(missing_metadata_pin="J2.2"), id="missing-metadata"),
        pytest.param(_source(same_symbol=True), id="same-native-symbol"),
    ),
)
def test_inapplicable_or_non_open_anchorless_cases_stay_quiet(observed: NetlistContract) -> None:
    assert (
        connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers(observed) == ()
    )


def test_ambiguous_target_net_assignment_stays_quiet() -> None:
    observed = _fault().model_copy(update={"nets": {**_fault().nets, "OTHER_NET": ("J1.2",)}})

    assert (
        connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers(observed) == ()
    )


def test_common_meaningful_anchor_routes_to_existing_higher_confidence_rule() -> None:
    anchored = _source(
        generic_peer="J2",
        assignments=(("GND", "GND"), ("+5V", None)),
        named_functions=("VCC", "Pin_2"),
        target_types=("power_in", "passive"),
    )

    assert (
        connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers(anchored) == ()
    )


def test_project_can_block_disable_or_exactly_ignore_the_opt_in_finding() -> None:
    observed = _fault()
    (default,) = _findings(observed)
    (blocked,) = _findings(
        observed,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="block", reason="Reviewed"),)
        ),
    )
    (disabled,) = _findings(
        observed,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="off", reason="Not applicable"),)
        ),
    )
    (ignored,) = _findings(
        observed,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="review", reason="Opt in"),),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID, fingerprint=default.fingerprint, reason="Reviewed"
                ),
            ),
        ),
    )

    assert default.mode == "off"
    assert blocked.mode == "block"
    assert disabled.disposition == "RULE_OFF"
    assert ignored.disposition == "IGNORED"


def test_candidate_cannot_be_rebound_to_changed_source_rows() -> None:
    candidate = connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers(
        _fault()
    )[0]

    with pytest.raises(ValueError, match="must match current native pin rows"):
        replace(
            candidate.source_evidence,
            observations=tuple(reversed(candidate.source_evidence.observations)),
        )


def test_report_is_stable_under_mapping_order() -> None:
    observed = _fault()
    policy = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="review", reason="Synthetic opt-in"),)
    )
    reordered = observed.model_copy(
        update={
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "components": dict(reversed(tuple(observed.components.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )
    (original,) = _findings(observed, policy)
    (reversed_finding,) = _findings(reordered, policy)

    assert (original.fingerprint, original.evidence) == (
        reversed_finding.fingerprint,
        reversed_finding.evidence,
    )
