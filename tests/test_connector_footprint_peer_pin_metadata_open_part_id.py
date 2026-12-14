"""Source-bound review of mixed-open exact-part connector metadata."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_pin_metadata_open_part_id import (
    connector_footprint_peer_pin_metadata_open_part_id_outliers,
)
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_pin_function_metadata_support import (
    metadata_peer_netlist as _source,
)
from tests.connector_footprint_peer_support import lint_report

RULE_ID = "connector.footprint_peer_pin_metadata_open_part_id"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _fault() -> NetlistContract:
    return _source(
        generic_peer="J2",
        assignments=(("GND", "GND"), ("+5V", None)),
        named_functions=("VCC", "Pin_2"),
        target_types=("power_in", "passive"),
    )


def _findings(
    observed: NetlistContract,
    policy: DesignLintPolicy | None = None,
) -> tuple:
    return tuple(item for item in lint_report(observed, policy).findings if item.rule_id == RULE_ID)


def test_exact_part_open_metadata_difference_is_localized_as_review() -> None:
    (finding,) = _findings(_fault())

    assert finding.mode == "review"
    assert finding.subject == "Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2"
    assert finding.evidence["peer_identity_basis"] == ("part_id",)
    assert finding.evidence["metadata_fields"] == ("function", "electrical_type")
    assert finding.evidence["peer_pin_functions"] == ("J1.2=VCC", "J2.2=Pin_2")
    assert finding.evidence["peer_pin_electrical_types"] == (
        "J1.2=power_in",
        "J2.2=passive",
    )
    assert finding.evidence["assignments"] == ("J1.2=+5V", "J2.2=<open>")
    assert finding.evidence["open_references"] == ("J2",)
    assert finding.evidence["assigned_references"] == ("J1",)
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert "do not establish that the open pin must be connected" in finding.message


def test_one_metadata_field_can_differ_without_inferring_a_pinout() -> None:
    observed = _source(
        generic_peer="none",
        assignments=(("GND", "GND"), ("+5V", None)),
        named_functions=("VCC", "VCC"),
        target_types=("power_in", "passive"),
    )

    (finding,) = _findings(observed)

    assert finding.evidence["metadata_fields"] == ("electrical_type",)


@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(
            _source(
                generic_peer="none",
                assignments=(("GND", "GND"), ("+5V", None)),
                named_functions=("VCC", "VCC"),
                target_types=("power_in", "power_in"),
            ),
            id="matching-metadata",
        ),
        pytest.param(
            _source(
                generic_peer="none",
                assignments=(("GND", "GND"), ("+5V", "+5V")),
                named_functions=("VCC", "VCC"),
                target_types=("power_in", "power_in"),
            ),
            id="matching-assignment",
        ),
        pytest.param(
            _source(
                generic_peer="none",
                assignments=(("GND", "GND"), (None, None)),
                named_functions=("VCC", "Pin_2"),
                target_types=("power_in", "passive"),
            ),
            id="all-open-target",
        ),
        pytest.param(
            _source(
                generic_peer="none",
                assignments=(("GND", "GND"), ("+5V", "+3V3")),
                named_functions=("VCC", "Pin_2"),
                target_types=("power_in", "passive"),
            ),
            id="split-assignment",
        ),
        pytest.param(
            _source(
                generic_peer="none",
                assignments=(("GND_A", "GND_B"), ("+5V", None)),
                named_functions=("VCC", "Pin_2"),
                target_types=("power_in", "passive"),
            ),
            id="no-common-anchor",
        ),
        pytest.param(
            _source(
                generic_peer="J2",
                assignments=(("GND", "GND"), ("+5V", None)),
                named_functions=("VCC", "Pin_2"),
                target_types=("power_in", "passive"),
                anchor_functions=("GND", "RETURN"),
            ),
            id="multiple-metadata-mismatches",
        ),
        pytest.param(_fault().model_copy(update={"dnp_components": ("J2",)}), id="dnp-peer"),
        pytest.param(_source(part_ids=(None, None)), id="missing-part-id"),
        pytest.param(_source(part_ids=("PART-A", "PART-B")), id="different-part-id"),
        pytest.param(_source(incomplete_inventory=True), id="incomplete-inventory"),
        pytest.param(_source(missing_metadata_pin="J2.2"), id="missing-metadata"),
        pytest.param(_source(same_symbol=True), id="same-native-symbol"),
    ),
)
def test_ambiguous_or_inapplicable_peer_evidence_stays_quiet(
    observed: NetlistContract,
) -> None:
    assert connector_footprint_peer_pin_metadata_open_part_id_outliers(observed) == ()


def test_ambiguous_target_net_assignment_stays_quiet() -> None:
    observed = _fault().model_copy(update={"nets": {**_fault().nets, "OTHER_NET": ("J1.2",)}})

    assert connector_footprint_peer_pin_metadata_open_part_id_outliers(observed) == ()


def test_report_is_stable_under_mapping_order() -> None:
    observed = _fault()
    reordered = observed.model_copy(
        update={
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "components": dict(reversed(tuple(observed.components.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )

    (original,) = _findings(observed)
    (reversed_finding,) = _findings(reordered)
    assert (original.fingerprint, original.evidence) == (
        reversed_finding.fingerprint,
        reversed_finding.evidence,
    )


def test_project_can_block_disable_or_exactly_ignore_the_finding() -> None:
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
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID, fingerprint=default.fingerprint, reason="Reviewed"
                ),
            )
        ),
    )

    assert blocked.mode == "block"
    assert disabled.disposition == "RULE_OFF"
    assert ignored.disposition == "IGNORED"


def test_candidate_cannot_be_rebound_to_changed_source_rows() -> None:
    candidate = connector_footprint_peer_pin_metadata_open_part_id_outliers(_fault())[0]

    with pytest.raises(ValueError, match="match current native pin rows"):
        replace(
            candidate.source_evidence,
            observations=tuple(reversed(candidate.source_evidence.observations)),
        )
