"""Deterministic review prompts for connected native power-input connector pins."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.design_lint_connectors_unreviewed_power_input import (
    RULE_ID,
    unreviewed_connected_power_input_candidates,
)
from kicad_tooling.hwrepo.models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    NetlistContract,
)
from tests.design_lint_fixtures.connector_unreviewed_power_input import (
    connected_power_input_connector,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]

NETLIST_SHA256 = "a" * 64


def _observed(
    *, dnp: bool = False, power_input: bool = True, connected: bool = True
) -> NetlistContract:
    observed = connected_power_input_connector(dnp=dnp)
    return observed.model_copy(
        update={
            "nets": {"PORT_SUPPLY": ("J1.1",)} if connected else {},
            "pin_electrical_types": {
                "J1.1": "power_in" if power_input else "passive",
                "J1.2": "passive",
            },
        }
    )


def _coverage(observed: NetlistContract, *, reviewed: bool = True) -> ConnectorCoverageReport:
    reviews = (
        (
            ConnectorInterfaceReview(
                reference="J1",
                disposition="not_applicable",
                basis="Synthetic control explicitly accounts for this local test connector",
            ),
        )
        if reviewed
        else ()
    )
    inventory_review = (
        ConnectorInventoryReview(basis="Synthetic review checked the complete symbol inventory")
        if reviewed
        else None
    )
    return evaluate_connector_coverage(observed, (), reviews, inventory_review=inventory_review)


def test_connected_unreviewed_power_input_contact_has_source_bound_review() -> None:
    observed = _observed()
    coverage = evaluate_connector_coverage(
        observed,
        (),
        (),
        inventory_review=ConnectorInventoryReview(
            basis="Synthetic review checked the complete symbol inventory"
        ),
    )

    candidates = unreviewed_connected_power_input_candidates(observed, coverage, NETLIST_SHA256)

    assert len(candidates) == 1
    finding = candidates[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == (
        "J1.1: assigned native power-input contact is not in connector review"
    )
    assert finding.evidence["component_pin"] == ("J1.1",)
    assert finding.evidence["assigned_nets"] == ("PORT_SUPPLY",)
    assert finding.evidence["native_electrical_type"] == ("power_in",)
    assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)


@pytest.mark.parametrize(
    ("observed", "inventory_reviewed"),
    [
        (_observed(connected=False), True),
        (_observed(power_input=False), True),
        (_observed(dnp=True), True),
        (_observed(), False),
    ],
)
def test_open_other_typed_dnp_and_unreviewed_scope_contacts_are_controls(
    observed: NetlistContract, inventory_reviewed: bool
) -> None:
    candidates = unreviewed_connected_power_input_candidates(
        observed, _coverage(observed, reviewed=inventory_reviewed), NETLIST_SHA256
    )

    assert candidates == ()


def test_explicit_connector_not_applicable_review_suppresses_the_prompt() -> None:
    observed = _observed()

    candidates = unreviewed_connected_power_input_candidates(
        observed, _coverage(observed), NETLIST_SHA256
    )

    assert candidates == ()


def test_missing_netlist_digest_does_not_emit_unbound_evidence() -> None:
    observed = _observed()
    coverage = _coverage(observed, reviewed=False)

    assert unreviewed_connected_power_input_candidates(observed, coverage, None) == ()


@pytest.mark.parametrize(
    ("pin_evidence_update", "observed_update"),
    [
        ({"nets": ("STALE_NET",)}, {}),
        ({}, {"pin_electrical_types": {"J1.1": "passive", "J1.2": "passive"}}),
    ],
)
def test_stale_connector_coverage_evidence_cannot_emit_a_finding(
    pin_evidence_update: dict[str, tuple[str, ...]], observed_update: dict[str, object]
) -> None:
    observed = _observed()
    coverage = evaluate_connector_coverage(
        observed,
        (),
        (),
        inventory_review=ConnectorInventoryReview(
            basis="Synthetic review checked the complete symbol inventory"
        ),
    )
    entry = coverage.entries[0]
    pin = entry.unreviewed_component_pin_evidence[0].model_copy(update=pin_evidence_update)
    stale_coverage = coverage.model_copy(
        update={
            "entries": (entry.model_copy(update={"unreviewed_component_pin_evidence": (pin,)}),)
        }
    )
    changed_observed = observed.model_copy(update=observed_update)

    assert (
        unreviewed_connected_power_input_candidates(
            changed_observed, stale_coverage, NETLIST_SHA256
        )
        == ()
    )


def test_findings_are_stable_under_net_and_component_mapping_order() -> None:
    observed = _observed()
    coverage = evaluate_connector_coverage(
        observed,
        (),
        (),
        inventory_review=ConnectorInventoryReview(
            basis="Synthetic review checked the complete symbol inventory"
        ),
    )
    reordered = observed.model_copy(
        update={
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )
    reordered_coverage = evaluate_connector_coverage(
        reordered,
        (),
        (),
        inventory_review=ConnectorInventoryReview(
            basis="Synthetic review checked the complete symbol inventory"
        ),
    )

    assert unreviewed_connected_power_input_candidates(
        observed, coverage, NETLIST_SHA256
    ) == unreviewed_connected_power_input_candidates(reordered, reordered_coverage, NETLIST_SHA256)
