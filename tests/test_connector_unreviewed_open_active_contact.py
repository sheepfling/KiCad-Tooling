"""Review named active connector contacts that are open and unaccounted."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.design_lint_connectors_unreviewed_open_active_contact import (
    RULE_ID,
    unreviewed_open_active_contact_candidates,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.design_lint_fixtures.connector_coverage import interface_record
from tests.design_lint_fixtures.connector_unreviewed_pinout import (
    unreviewed_connector_pinout_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]

NETLIST_SHA256 = "a" * 64
INVENTORY_BASIS = "Synthetic review covered the complete connector inventory"
SIGNAL_TYPES = ("input", "output", "bidirectional", "tri_state", "open_collector", "open_emitter")


def _coverage(
    observed: NetlistContract,
    *,
    reviews: tuple[ConnectorInterfaceReview, ...] = (),
    inventory_reviewed: bool = True,
) -> ConnectorCoverageReport:
    inventory = ConnectorInventoryReview(basis=INVENTORY_BASIS) if inventory_reviewed else None
    return evaluate_connector_coverage(observed, (), reviews, inventory_review=inventory)


def _candidates(
    observed: NetlistContract,
    *,
    reviews: tuple[ConnectorInterfaceReview, ...] = (),
    inventory_reviewed: bool = True,
    netlist_sha256: str | None = NETLIST_SHA256,
):
    return unreviewed_open_active_contact_candidates(
        observed,
        _coverage(observed, reviews=reviews, inventory_reviewed=inventory_reviewed),
        netlist_sha256,
    )


def test_open_named_active_contact_gets_source_bound_pinout_review() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="input", connected=False)
    coverage = _coverage(observed)

    findings = unreviewed_open_active_contact_candidates(observed, coverage, NETLIST_SHA256)

    assert coverage.status == "UNDECLARED"
    assert [item.subject for item in findings] == [
        "J1.1: open active connector contact is not in connector review"
    ]
    finding = findings[0]
    assert finding.rule_id == RULE_ID
    assert finding.evidence["component_pin"] == ("J1.1",)
    assert finding.evidence["native_electrical_type"] == ("input",)
    assert finding.evidence["native_symbol_function"] == ("UART_TX",)
    assert finding.evidence["assigned_nets"] == ()
    assert finding.evidence["connector_inventory_review_basis"] == (INVENTORY_BASIS,)
    assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
    assert "intentional-open reason" in finding.message
    assert "do not establish the protocol" in finding.message
    assert "PCB continuity" in finding.message


@pytest.mark.parametrize("electrical_type", SIGNAL_TYPES)
@pytest.mark.parametrize("function", ("UART_RX", "SDA", "SCL", "D+", "D-", "IRQ_N"))
def test_named_open_active_signal_contacts_are_reviewed(
    electrical_type: str,
    function: str,
) -> None:
    observed = unreviewed_connector_pinout_netlist(
        function=function,
        electrical_type=electrical_type,
        connected=False,
    )

    findings = _candidates(observed)

    assert len(findings) == 1
    assert findings[0].evidence["native_electrical_type"] == (electrical_type,)
    assert findings[0].evidence["native_symbol_function"] == (function,)
    assert findings[0].evidence["assigned_nets"] == ()


@pytest.mark.parametrize("function", ("VBUS", "USB_VBUS", "+5V", "GND", "AGND", "0V", "VSS", "RTN"))
def test_supply_and_return_names_remain_with_specific_checks(function: str) -> None:
    assert (
        _candidates(
            unreviewed_connector_pinout_netlist(
                function=function,
                electrical_type="input",
                connected=False,
            )
        )
        == ()
    )


@pytest.mark.parametrize(
    ("function", "electrical_type", "dnp"),
    (
        pytest.param("Pin_1", "input", False, id="generic-function"),
        pytest.param("4", "input", False, id="numeric-only-function"),
        pytest.param("UART_TX", "passive", False, id="passive-owned-by-sibling-rule"),
        pytest.param("UART_TX", "power_in", False, id="power-input-owned-by-specific-rule"),
        pytest.param("UART_TX", "power_out", False, id="power-output-owned-by-specific-rule"),
        pytest.param("UART_TX", "unspecified", False, id="unsupported-electrical-type"),
        pytest.param("UART_TX", "input", True, id="dnp-connector"),
    ),
)
def test_generic_out_of_scope_and_dnp_pins_are_controls(
    function: str,
    electrical_type: str,
    dnp: bool,
) -> None:
    observed = unreviewed_connector_pinout_netlist(
        function=function,
        electrical_type=electrical_type,
        connected=False,
        dnp=dnp,
    )

    assert _candidates(observed) == ()


def test_connected_active_contact_is_a_control() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="input", connected=True)

    assert _candidates(observed) == ()


def test_complete_pinout_with_reasoned_open_contact_suppresses_prompt() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="input", connected=False)
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout maps both contacts and records the intentional open",
        interface_id="debug-port",
        pin_map={"1": "2", "2": "1"},
        unconnected_pin_reasons={"1": "Reserved by the connector variant"},
    )
    coverage = evaluate_connector_coverage(
        observed,
        ("debug-port",),
        (review,),
        interfaces={"debug-port": interface_record()},
        inventory_review=ConnectorInventoryReview(basis=INVENTORY_BASIS),
        interface_catalog_path="interfaces.json",
        interface_catalog_sha256="b" * 64,
    )

    assert coverage.status == "COMPLETE"
    assert unreviewed_open_active_contact_candidates(observed, coverage, NETLIST_SHA256) == ()


def test_current_inventory_basis_and_native_digest_are_required() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="input", connected=False)

    assert _candidates(observed, inventory_reviewed=False) == ()
    assert _candidates(observed, netlist_sha256=None) == ()


def test_stale_pin_function_evidence_cannot_create_candidate() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="input", connected=False)
    coverage = _coverage(observed)
    changed = observed.model_copy(update={"pin_functions": {"J1.1": "UART_CTS", "J1.2": "GND"}})

    assert unreviewed_open_active_contact_candidates(changed, coverage, NETLIST_SHA256) == ()


def test_candidate_order_is_stable_under_native_mapping_reordering() -> None:
    forward = NetlistContract(
        components={
            "J1": ComponentContract(value="Synthetic A", footprint="Synthetic:Header"),
            "J2": ComponentContract(value="Synthetic B", footprint="Synthetic:Header"),
        },
        nets={"GND": ("J1.2", "J2.2")},
        component_symbols={"J1": "Synthetic:Connector", "J2": "Synthetic:Connector"},
        component_pin_numbers={"J1": ("1", "2"), "J2": ("1", "2")},
        pin_functions={"J1.1": "UART_TX", "J1.2": "GND", "J2.1": "UART_RX", "J2.2": "GND"},
        pin_electrical_types={
            "J1.1": "output",
            "J1.2": "passive",
            "J2.1": "input",
            "J2.2": "passive",
        },
    )
    reversed_order = forward.model_copy(
        update={
            "components": dict(reversed(tuple(forward.components.items()))),
            "nets": dict(reversed(tuple(forward.nets.items()))),
            "component_symbols": dict(reversed(tuple(forward.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(forward.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(forward.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(forward.pin_electrical_types.items()))),
        }
    )

    first = unreviewed_open_active_contact_candidates(forward, _coverage(forward), NETLIST_SHA256)
    second = unreviewed_open_active_contact_candidates(
        reversed_order,
        _coverage(reversed_order),
        NETLIST_SHA256,
    )
    assert first == second
    assert [item.subject for item in first] == [
        "J1.1: open active connector contact is not in connector review",
        "J2.1: open active connector contact is not in connector review",
    ]
