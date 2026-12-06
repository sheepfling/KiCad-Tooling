"""Review assigned passive return contacts omitted from connector pinouts."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.design_lint_connectors_unreviewed_passive_return import (
    RULE_ID,
    unreviewed_passive_return_candidates,
)
from kicad_tooling.hwrepo.models import InterfacePin, InterfaceRecord
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.connector_unreviewed_passive_return import (
    passive_return_connector_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]

NETLIST_SHA256 = "e" * 64


def _coverage(
    observed: NetlistContract,
    *,
    reviews: tuple[ConnectorInterfaceReview, ...] = (),
    interfaces: dict[str, InterfaceRecord] | None = None,
    inventory_reviewed: bool = True,
):
    inventory = (
        ConnectorInventoryReview(basis="Synthetic review covered the complete connector inventory")
        if inventory_reviewed
        else None
    )
    return evaluate_connector_coverage(
        observed,
        tuple(interfaces or ()),
        reviews,
        interfaces=interfaces,
        inventory_review=inventory,
    )


def _candidates(
    observed: NetlistContract,
    *,
    reviews: tuple[ConnectorInterfaceReview, ...] = (),
    interfaces: dict[str, InterfaceRecord] | None = None,
    inventory_reviewed: bool = True,
    netlist_sha256: str | None = NETLIST_SHA256,
):
    return unreviewed_passive_return_candidates(
        observed,
        _coverage(
            observed,
            reviews=reviews,
            interfaces=interfaces,
            inventory_reviewed=inventory_reviewed,
        ),
        netlist_sha256,
    )


def test_assigned_passive_returns_prompt_for_pinout_review_without_joining_domains() -> None:
    observed = passive_return_connector_netlist()

    findings = _candidates(observed)

    assert [item.subject for item in findings] == [
        "J1.1: assigned passive return contact is not in connector review",
        "J2.1: assigned passive return contact is not in connector review",
    ]
    assert observed.nets["RETURN_A"] != observed.nets["RETURN_B"]
    for finding in findings:
        assert finding.rule_id == RULE_ID
        assert finding.evidence["native_electrical_type"] == ("passive",)
        assert finding.evidence["native_symbol_function"] == ("GND",)
        assert finding.evidence["recognized_return_role"] == ("ground/return",)
        assert finding.evidence["connector_inventory_review_basis"] == (
            "Synthetic review covered the complete connector inventory",
        )
        assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
        assert "does not say that separate returns should be joined" in finding.message
        assert "does not prove PCB continuity" in finding.message


@pytest.mark.parametrize("function", ("AGND", "0V PWM", "VSS", "RTN", "RETURN"))
def test_recognized_return_function_aliases_are_reviewed(function: str) -> None:
    findings = _candidates(passive_return_connector_netlist(function=function))

    assert len(findings) == 2
    assert {item.evidence["native_symbol_function"] for item in findings} == {(function,)}


@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(passive_return_connector_netlist(connected=False), id="open"),
        pytest.param(passive_return_connector_netlist(function="SHIELD"), id="shield"),
        pytest.param(
            passive_return_connector_netlist(function="SHIELD_GND"), id="shield-return-compound"
        ),
        pytest.param(passive_return_connector_netlist(function="CHASSIS"), id="chassis"),
        pytest.param(passive_return_connector_netlist(function="EARTH"), id="earth"),
        pytest.param(passive_return_connector_netlist(function="VBUS"), id="supply"),
        pytest.param(passive_return_connector_netlist(function="DATA"), id="signal"),
        pytest.param(
            passive_return_connector_netlist(electrical_type="power_in"),
            id="directional-type",
        ),
        pytest.param(passive_return_connector_netlist(dnp_references=("J1", "J2")), id="dnp"),
    ),
)
def test_open_shield_supply_signal_directional_and_dnp_cases_stay_quiet(
    observed: NetlistContract,
) -> None:
    assert _candidates(observed) == ()


def test_no_inventory_review_or_netlist_digest_does_not_emit_unbound_candidate() -> None:
    observed = passive_return_connector_netlist()

    assert _candidates(observed, inventory_reviewed=False) == ()
    assert _candidates(observed, netlist_sha256=None) == ()


def test_explicit_not_applicable_disposition_accounts_for_connector() -> None:
    observed = passive_return_connector_netlist()
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="not_applicable",
            basis="Synthetic review explicitly accounts for this connector",
        )
        for reference in ("J1", "J2")
    )

    assert _candidates(observed, reviews=reviews) == ()


def test_authored_return_pin_maps_can_preserve_separate_domains() -> None:
    observed = passive_return_connector_netlist()
    interfaces: dict[str, InterfaceRecord] = {}
    reviews = []
    for index, reference in enumerate(("J1", "J2"), start=1):
        interface_id = f"return-port-{index}"
        interfaces[interface_id] = InterfaceRecord(
            id=interface_id,
            revision="synthetic-1",
            pins=(
                InterfacePin(
                    number="1",
                    signal=f"RETURN_{index}",
                    role="return",
                    direction="passive",
                    voltage_domain=f"return-domain-{index}",
                    mating="return",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                ),
            ),
        )
        reviews.append(
            ConnectorInterfaceReview(
                reference=reference,
                disposition="interface",
                basis=f"Synthetic pinout records connector {reference}'s separate return role",
                interface_id=interface_id,
                pin_map={"1": "1"},
            )
        )

    coverage = _coverage(observed, reviews=tuple(reviews), interfaces=interfaces)

    assert coverage.status == "INCOMPLETE"
    assert all("1" not in item.component_pins_unaccounted for item in coverage.entries)
    assert _candidates(observed, reviews=tuple(reviews), interfaces=interfaces) == ()


def test_stale_native_function_type_or_net_membership_cannot_create_candidate() -> None:
    observed = passive_return_connector_netlist()
    coverage = _coverage(observed)
    entry = coverage.entries[0]
    pin = entry.unreviewed_component_pin_evidence[0]

    for field, value in (
        ("symbol_function", "DATA"),
        ("electrical_type", "power_in"),
        ("nets", ("STALE_RETURN",)),
    ):
        stale_entry = entry.model_copy(
            update={
                "unreviewed_component_pin_evidence": (
                    pin.model_copy(update={field: value}),
                    *entry.unreviewed_component_pin_evidence[1:],
                )
            }
        )
        stale_coverage = coverage.model_copy(
            update={"entries": (stale_entry, *coverage.entries[1:])}
        )
        assert [
            item.evidence["component_pin"][0]
            for item in unreviewed_passive_return_candidates(
                observed, stale_coverage, NETLIST_SHA256
            )
        ] == ["J2.1"]


def test_candidate_order_does_not_depend_on_netlist_mapping_order() -> None:
    observed = passive_return_connector_netlist()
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

    assert _candidates(reordered) == _candidates(observed)
