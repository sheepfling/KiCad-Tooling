"""Review passive connector supply contacts omitted from the authored pinout."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.design_lint_connectors_unreviewed_passive_supply import (
    RULE_ID,
    unreviewed_passive_supply_candidates,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures import (
    generic_connector_passive_supply_netlist,
    generic_connector_power_output_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]

NETLIST_SHA256 = "d" * 64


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
    return unreviewed_passive_supply_candidates(
        observed,
        _coverage(observed, reviews=reviews, inventory_reviewed=inventory_reviewed),
        netlist_sha256,
    )


def test_assigned_passive_named_supply_contacts_need_pinout_review() -> None:
    observed = generic_connector_passive_supply_netlist()

    findings = _candidates(observed)

    assert [item.subject for item in findings] == [
        "J1.1: assigned passive supply contact is not in connector review",
        "J2.1: assigned passive supply contact is not in connector review",
    ]
    for finding in findings:
        assert finding.rule_id == RULE_ID
        assert finding.evidence["native_electrical_type"] == ("passive",)
        assert finding.evidence["native_symbol_function"] == ("VBUS",)
        assert finding.evidence["recognized_supply_category"] == ("vbus",)
        assert finding.evidence["assigned_nets"] == ("+5V",)
        assert finding.evidence["connector_inventory_review_basis"] == (
            "Synthetic review checked the complete connector inventory",
        )
        assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
        assert "does not establish the contact's voltage, direction, board role" in finding.message


@pytest.mark.parametrize(
    ("function", "expected_category"),
    (
        pytest.param("VBUS", "vbus", id="exact-vbus"),
        pytest.param("USB_VBUS", "vbus", id="unambiguous-compound-vbus"),
        pytest.param("+5V", "5v", id="named-voltage"),
    ),
)
def test_bounded_supply_functions_have_stable_categories(
    function: str,
    expected_category: str,
) -> None:
    findings = _candidates(generic_connector_passive_supply_netlist(function=function))

    assert len(findings) == 2
    assert {item.evidence["recognized_supply_category"] for item in findings} == {
        (expected_category,)
    }


@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(generic_connector_passive_supply_netlist(connected=False), id="open-contact"),
        pytest.param(
            generic_connector_passive_supply_netlist(function="VBUS_SENSE"),
            id="qualified-sense-function",
        ),
        pytest.param(generic_connector_passive_supply_netlist(function="GND"), id="return"),
        pytest.param(generic_connector_passive_supply_netlist(function="DATA"), id="signal"),
        pytest.param(
            generic_connector_passive_supply_netlist(dnp_references=("J1", "J2")), id="dnp"
        ),
        pytest.param(
            generic_connector_power_output_netlist(connected=True, function="VBUS"),
            id="power-output-type-owned-by-specific-rule",
        ),
    ),
)
def test_open_qualified_return_signal_dnp_and_directional_contacts_are_controls(
    observed: NetlistContract,
) -> None:
    assert _candidates(observed) == ()


def test_absent_inventory_review_does_not_emit_unbound_pinout_prompt() -> None:
    observed = generic_connector_passive_supply_netlist()

    assert _candidates(observed, inventory_reviewed=False) == ()


def test_explicit_connector_not_applicable_disposition_suppresses_prompt() -> None:
    observed = generic_connector_passive_supply_netlist()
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
    ("field", "stale_value"),
    (
        pytest.param("symbol_function", "VBUS_SENSE", id="stale-native-function"),
        pytest.param("electrical_type", "power_out", id="stale-native-type"),
        pytest.param("nets", ("STALE_NET",), id="stale-net-membership"),
    ),
)
def test_stale_pinout_evidence_cannot_create_a_supply_prompt(
    field: str,
    stale_value: object,
) -> None:
    observed = generic_connector_passive_supply_netlist()
    coverage = _coverage(observed)
    entries = tuple(
        entry.model_copy(
            update={
                "unreviewed_component_pin_evidence": tuple(
                    pin.model_copy(update={field: stale_value})
                    for pin in entry.unreviewed_component_pin_evidence
                )
            }
        )
        for entry in coverage.entries
    )

    assert (
        unreviewed_passive_supply_candidates(
            observed,
            coverage.model_copy(update={"entries": entries}),
            NETLIST_SHA256,
        )
        == ()
    )


def test_missing_netlist_digest_does_not_emit_unbound_evidence() -> None:
    observed = generic_connector_passive_supply_netlist()

    assert _candidates(observed, netlist_sha256=None) == ()


def test_finding_is_order_stable() -> None:
    observed = generic_connector_passive_supply_netlist()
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

    assert _candidates(observed) == _candidates(reordered)
