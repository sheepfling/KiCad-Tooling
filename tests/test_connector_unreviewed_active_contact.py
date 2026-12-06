"""Review named active connector contacts omitted from pinout coverage."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.design_lint_connector_candidate_dispatch import connector_candidates
from kicad_tooling.hwrepo.design_lint_connectors_unreviewed_active_contact import (
    RULE_ID,
    unreviewed_active_contact_candidates,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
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
    return unreviewed_active_contact_candidates(
        observed,
        _coverage(observed, reviews=reviews, inventory_reviewed=inventory_reviewed),
        netlist_sha256,
    )


def test_assigned_named_active_contact_gets_source_bound_pinout_review() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="input")
    coverage = _coverage(observed)

    findings = unreviewed_active_contact_candidates(observed, coverage, NETLIST_SHA256)

    assert coverage.status == "UNDECLARED"
    assert [item.subject for item in findings] == [
        "J1.1: assigned active connector contact is not in connector review"
    ]
    finding = findings[0]
    assert finding.rule_id == RULE_ID
    assert finding.evidence["component_pin"] == ("J1.1",)
    assert finding.evidence["native_electrical_type"] == ("input",)
    assert finding.evidence["native_symbol_function"] == ("UART_TX",)
    assert finding.evidence["assigned_nets"] == ("UART_TX",)
    assert finding.evidence["connector_inventory_review_basis"] == (INVENTORY_BASIS,)
    assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
    assert "do not establish the protocol" in finding.message
    assert "or PCB continuity" in finding.message

    all_candidates = connector_candidates(
        observed,
        connector_coverage=coverage,
        netlist_sha256=NETLIST_SHA256,
    )
    active_findings = tuple(item for item in all_candidates if "J1.1" in item.subject)
    assert tuple(item.rule_id for item in active_findings) == (RULE_ID,)


@pytest.mark.parametrize("electrical_type", SIGNAL_TYPES)
@pytest.mark.parametrize("function", ("UART_RX", "SDA", "SCL", "D+", "D-", "IRQ_N"))
def test_named_active_signal_contacts_are_reviewed(electrical_type: str, function: str) -> None:
    observed = unreviewed_connector_pinout_netlist(
        function=function,
        electrical_type=electrical_type,
    )

    findings = _candidates(observed)

    assert len(findings) == 1
    assert findings[0].evidence["native_electrical_type"] == (electrical_type,)
    assert findings[0].evidence["native_symbol_function"] == (function,)


@pytest.mark.parametrize("function", ("VBUS", "USB_VBUS", "+5V", "GND", "AGND", "0V", "VSS", "RTN"))
def test_supply_and_return_function_names_remain_with_specific_checks(function: str) -> None:
    assert (
        _candidates(unreviewed_connector_pinout_netlist(function=function, electrical_type="input"))
        == ()
    )


@pytest.mark.parametrize(
    ("function", "electrical_type", "connected", "dnp"),
    (
        pytest.param("Pin_1", "input", True, False, id="generic-function"),
        pytest.param("4", "input", True, False, id="numeric-only-function"),
        pytest.param("UART_TX", "passive", True, False, id="passive-owned-by-sibling-rule"),
        pytest.param("UART_TX", "power_in", True, False, id="power-input-owned-by-specific-rule"),
        pytest.param("UART_TX", "power_out", True, False, id="power-output-owned-by-specific-rule"),
        pytest.param("UART_TX", "input", False, False, id="open-pin"),
        pytest.param("UART_TX", "bidirectional", True, True, id="dnp-connector"),
        pytest.param("UART_TX", "unspecified", True, False, id="unsupported-electrical-type"),
    ),
)
def test_generic_out_of_scope_open_and_dnp_pins_are_controls(
    function: str,
    electrical_type: str,
    connected: bool,
    dnp: bool,
) -> None:
    observed = unreviewed_connector_pinout_netlist(
        function=function,
        electrical_type=electrical_type,
        connected=connected,
        dnp=dnp,
    )

    assert _candidates(observed) == ()


def test_complete_inventory_basis_and_current_native_digest_are_required() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="input")

    assert _candidates(observed, inventory_reviewed=False) == ()
    assert _candidates(observed, netlist_sha256=None) == ()


def test_explicit_not_applicable_disposition_suppresses_prompt() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="bidirectional")
    reviews = (
        ConnectorInterfaceReview(
            reference="J1",
            disposition="not_applicable",
            basis="Synthetic review identified this as an internal test connector",
        ),
    )

    assert _candidates(observed, reviews=reviews) == ()


def test_stale_function_type_or_net_evidence_cannot_create_candidate() -> None:
    observed = unreviewed_connector_pinout_netlist(electrical_type="input")
    coverage = _coverage(observed)
    entry = coverage.entries[0]
    pin = entry.unreviewed_component_pin_evidence[0]

    for field, value in (
        ("symbol_function", "UART_RX"),
        ("electrical_type", "output"),
        ("nets", ("STALE_NET",)),
    ):
        stale_entry = entry.model_copy(
            update={
                "unreviewed_component_pin_evidence": (
                    pin.model_copy(update={field: value}),
                    *entry.unreviewed_component_pin_evidence[1:],
                )
            }
        )
        stale_coverage = coverage.model_copy(update={"entries": (stale_entry,)})
        assert unreviewed_active_contact_candidates(observed, stale_coverage, NETLIST_SHA256) == ()


def test_candidate_order_is_stable_under_native_mapping_reordering() -> None:
    observed = unreviewed_connector_pinout_netlist(
        function="SDA",
        electrical_type="bidirectional",
    )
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
