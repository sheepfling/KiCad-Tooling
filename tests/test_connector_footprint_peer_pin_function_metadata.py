"""Source-bound lint for generic pin-function metadata across exact-part peers."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_pin_function_metadata import (
    connector_footprint_peer_pin_function_metadata_gaps,
)
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_pin_function_metadata_support import (
    metadata_peer_netlist as _source,
)
from tests.connector_footprint_peer_support import lint_report

RULE_ID = "connector.footprint_peer_pin_function_metadata_incomplete"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("field", ("pin_functions", "pin_electrical_types"))
@pytest.mark.parametrize("reverse", (False, True))
def test_ambiguous_native_metadata_cannot_establish_peer_function_review(
    field: str, reverse: bool
) -> None:
    observed = _source()
    assert connector_footprint_peer_pin_function_metadata_gaps(observed)
    entries = dict(getattr(observed, field))
    entries["j2.2"] = entries["J2.2"]
    if reverse:
        entries = dict(reversed(tuple(entries.items())))
    assert not connector_footprint_peer_pin_function_metadata_gaps(
        observed.model_copy(update={field: entries})
    )


@pytest.mark.parametrize("pin", ("J1.1", "J1.2"))
@pytest.mark.parametrize("conflict", ("multiple_nets", "no_connect", "open"))
def test_unreliable_native_assignment_cannot_anchor_metadata_review(
    pin: str, conflict: str
) -> None:
    observed = _source()
    assert connector_footprint_peer_pin_function_metadata_gaps(observed)
    if conflict == "multiple_nets":
        changed = observed.model_copy(update={"nets": {**observed.nets, "OTHER": (pin,)}})
    elif conflict == "no_connect":
        changed = observed.model_copy(
            update={"pin_electrical_types": {**observed.pin_electrical_types, pin: "no_connect"}}
        )
    else:
        changed = observed.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert connector_footprint_peer_pin_function_metadata_gaps(changed) == ()


def _findings(
    observed: NetlistContract,
    policy: DesignLintPolicy | None = None,
) -> tuple:
    return tuple(item for item in lint_report(observed, policy).findings if item.rule_id == RULE_ID)


def test_generic_function_peer_is_localized_with_exact_assignment_and_anchor() -> None:
    observed = _source()

    (finding,) = _findings(observed)

    assert finding.mode == "review"
    assert finding.subject == "Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2"
    assert finding.evidence["peer_identity_basis"] == ("part_id",)
    assert finding.evidence["generic_function_peers"] == ("J1",)
    assert finding.evidence["named_function"] == ("UART_TX",)
    assert finding.evidence["peer_pin_functions"] == ("J1.2=Pin_2", "J2.2=UART_TX")
    assert finding.evidence["peer_pin_electrical_types"] == (
        "J1.2=passive",
        "J2.2=passive",
    )
    assert finding.evidence["assignments"] == ("J1.2=DATA", "J2.2=DATA")
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert "do not establish which function is correct" in finding.message
    assert "pin must be connected" in finding.message


def test_generic_function_peer_is_detected_on_either_connector() -> None:
    (finding,) = _findings(_source(generic_peer="J2"))

    assert finding.evidence["generic_function_peers"] == ("J2",)
    assert finding.evidence["peer_pin_functions"] == ("J1.2=UART_TX", "J2.2=Pin_2")


@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(_source(generic_peer="none"), id="matching-named-functions"),
        pytest.param(
            _source(named_functions=("Pin_2", "Pin_2")),
            id="matching-generic-functions",
        ),
        pytest.param(
            _source(anchor_functions=("Pin_1", "Pin_1")),
            id="no-meaningful-anchor",
        ),
        pytest.param(
            _source(anchor_functions=("GND", "RETURN")),
            id="multiple-function-mismatches",
        ),
        pytest.param(_source(part_ids=(None, None)), id="missing-part-id"),
        pytest.param(_source(part_ids=("SYNTHETIC-PART", "OTHER-PART")), id="different-part-id"),
        pytest.param(_source(dnp=("J2",)), id="dnp-peer"),
        pytest.param(_source(incomplete_inventory=True), id="incomplete-inventory"),
        pytest.param(_source(missing_metadata_pin="J2.2"), id="missing-pin-metadata"),
        pytest.param(_source(target_types=("passive", "input")), id="type-disagreement"),
        pytest.param(_source(anchor_types=("passive", "input")), id="anchor-type-disagreement"),
        pytest.param(_source(same_symbol=True), id="same-native-symbol"),
        pytest.param(
            _source(assignments=(("RETURN", "RETURN"), ("DATA_A", "DATA_B"))),
            id="split-target-assignment",
        ),
        pytest.param(
            _source(assignments=(("RETURN", "RETURN"), (None, "DATA"))),
            id="open-target-assignment",
        ),
        pytest.param(
            _source(assignments=(("RETURN_A", "RETURN_B"), ("DATA", "DATA"))),
            id="no-common-anchor-assignment",
        ),
    ),
)
def test_incomplete_or_ambiguous_peer_evidence_stays_quiet(observed: NetlistContract) -> None:
    assert connector_footprint_peer_pin_function_metadata_gaps(observed) == ()


def test_report_is_order_stable_and_common_named_function_clears_review() -> None:
    observed = _source()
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

    common = _source(generic_peer="none")
    assert _findings(common) == ()


def test_project_can_block_disable_or_exactly_ignore_the_finding() -> None:
    observed = _source()
    default = _findings(observed)[0]
    blocked = _findings(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project promotes this connector metadata review.",
                ),
            )
        ),
    )
    disabled = _findings(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic project does not compare these alternate symbols.",
                ),
            )
        ),
    )
    ignored = _findings(
        observed,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=default.fingerprint,
                    reason="Synthetic peer metadata was reviewed.",
                ),
            )
        ),
    )

    assert blocked[0].mode == "block"
    assert disabled[0].disposition == "RULE_OFF"
    assert ignored[0].disposition == "IGNORED"


def test_candidate_cannot_be_rebound_to_changed_source_rows() -> None:
    observed = _source()
    candidate = connector_footprint_peer_pin_function_metadata_gaps(observed)[0]
    evidence = candidate.source_evidence
    with pytest.raises(ValueError, match="match current native pin rows"):
        replace(evidence, observations=tuple(reversed(evidence.observations)))
