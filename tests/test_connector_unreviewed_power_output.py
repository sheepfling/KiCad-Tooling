"""Deterministic review prompts for connected native power-output connector pins."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.design_lint_connectors_unreviewed_power_output import (
    RULE_ID,
    unreviewed_connected_power_output_candidates,
)
from kicad_tooling.hwrepo.models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    NetlistContract,
)
from tests.design_lint_fixtures import (
    generic_connector_power_input_netlist,
    generic_connector_power_output_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]

NETLIST_SHA256 = "c" * 64


def _coverage(
    observed: NetlistContract,
    *,
    reviews: tuple[ConnectorInterfaceReview, ...] = (),
    inventory_reviewed: bool = True,
) -> ConnectorCoverageReport:
    inventory = (
        ConnectorInventoryReview(basis="Synthetic review checked the complete connector inventory")
        if inventory_reviewed
        else None
    )
    return evaluate_connector_coverage(observed, (), reviews, inventory_review=inventory)


def _candidates(
    observed: NetlistContract,
    *,
    inventory_reviewed: bool = True,
    reviews: tuple[ConnectorInterfaceReview, ...] = (),
    netlist_sha256: str | None = NETLIST_SHA256,
):
    return unreviewed_connected_power_output_candidates(
        observed,
        _coverage(observed, reviews=reviews, inventory_reviewed=inventory_reviewed),
        netlist_sha256,
    )


def test_assigned_unreviewed_power_output_contacts_have_source_bound_review() -> None:
    observed = generic_connector_power_output_netlist(connected=True)

    findings = _candidates(observed)

    assert [item.subject for item in findings] == [
        "J1.1: assigned native power-output contact is not in connector review",
        "J2.1: assigned native power-output contact is not in connector review",
    ]
    for finding in findings:
        assert finding.rule_id == RULE_ID
        assert finding.evidence["native_electrical_type"] == ("power_out",)
        assert finding.evidence["assigned_nets"] == ("+5V",)
        assert finding.evidence["connector_inventory_review_basis"] == (
            "Synthetic review checked the complete connector inventory",
        )
        assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
        assert "does not establish that the contact is a board power source" in finding.message


@pytest.mark.parametrize(
    ("observed", "inventory_reviewed"),
    (
        pytest.param(generic_connector_power_output_netlist(), True, id="open-contact"),
        pytest.param(
            generic_connector_power_input_netlist(connected=True), True, id="power-input-type"
        ),
        pytest.param(
            generic_connector_power_input_netlist(connected=True, electrical_type="passive"),
            True,
            id="passive-type",
        ),
        pytest.param(
            generic_connector_power_output_netlist(connected=True, dnp_references=("J1", "J2")),
            True,
            id="dnp",
        ),
        pytest.param(
            generic_connector_power_output_netlist(connected=True), False, id="no-inventory-review"
        ),
    ),
)
def test_open_other_typed_dnp_and_unreviewed_scope_contacts_are_controls(
    observed: NetlistContract,
    inventory_reviewed: bool,
) -> None:
    assert _candidates(observed, inventory_reviewed=inventory_reviewed) == ()


def test_explicit_connector_not_applicable_review_suppresses_the_prompt() -> None:
    observed = generic_connector_power_output_netlist(connected=True)
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="not_applicable",
            basis="Synthetic control explicitly accounts for this connector",
        )
        for reference in ("J1", "J2")
    )

    assert _candidates(observed, reviews=reviews) == ()


@pytest.mark.parametrize(
    ("stale_type", "stale_nets"),
    ((False, True), (True, False)),
    ids=("stale-net-membership", "stale-native-type"),
)
def test_stale_connector_pin_evidence_cannot_emit_a_finding(
    stale_type: bool,
    stale_nets: bool,
) -> None:
    observed = generic_connector_power_output_netlist(connected=True)
    coverage = _coverage(observed)
    entries = tuple(
        entry.model_copy(
            update={
                "unreviewed_component_pin_evidence": tuple(
                    pin.model_copy(
                        update={
                            **({"electrical_type": "passive"} if stale_type else {}),
                            **({"nets": ("STALE_NET",)} if stale_nets else {}),
                        }
                    )
                    for pin in entry.unreviewed_component_pin_evidence
                )
            }
        )
        for entry in coverage.entries
    )
    stale_coverage = coverage.model_copy(update={"entries": entries})

    assert (
        unreviewed_connected_power_output_candidates(observed, stale_coverage, NETLIST_SHA256) == ()
    )


def test_missing_netlist_digest_does_not_emit_unbound_evidence() -> None:
    observed = generic_connector_power_output_netlist(connected=True)

    assert _candidates(observed, netlist_sha256=None) == ()


def test_findings_are_stable_under_net_and_pin_mapping_order() -> None:
    observed = generic_connector_power_output_netlist(connected=True)
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )

    assert _candidates(observed) == unreviewed_connected_power_output_candidates(
        reordered, _coverage(reordered), NETLIST_SHA256
    )
