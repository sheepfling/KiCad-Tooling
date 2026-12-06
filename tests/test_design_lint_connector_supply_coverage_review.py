"""Review mapped connector supplies when no power contract exists."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from kicad_tooling.hwrepo.design_lint_power_connector_supply_coverage_review import (
    connector_supply_coverage_configuration_candidates,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.connector_coverage import (
    connector_supply_role_catalog,
    connector_supply_role_netlist,
    connector_supply_role_reviews,
    inventory_review,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
]

RULE_ID = "power.connector_supply_coverage_unconfigured"
NATIVE_NETLIST_SHA256 = "a" * 64


def _coverage(observed: NetlistContract) -> ConnectorCoverageReport:
    return evaluate_connector_coverage(
        observed,
        ("usb-power", "serial-power"),
        connector_supply_role_reviews(),
        interfaces=connector_supply_role_catalog(),
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="b" * 64,
        inventory_review=inventory_review(),
    )


def _coverage_with_open_serial_supply(observed: NetlistContract) -> ConnectorCoverageReport:
    reviews = tuple(
        review.model_copy(update={"unconnected_pin_reasons": {"5": "Synthetic open contact"}})
        if review.reference == "J2"
        else review
        for review in connector_supply_role_reviews()
    )
    return evaluate_connector_coverage(
        observed,
        ("usb-power", "serial-power"),
        reviews,
        interfaces=connector_supply_role_catalog(),
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="b" * 64,
        inventory_review=inventory_review(),
    )


def _missing_configuration() -> PowerConnectivityCoverageConfiguration:
    return PowerConnectivityCoverageConfiguration(
        status="missing",
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_matched_supplies_prompt_per_connector_without_power_contract() -> None:
    observed = connector_supply_role_netlist()

    candidates = connector_supply_coverage_configuration_candidates(
        observed,
        _missing_configuration(),
        _coverage(observed),
    )

    assert tuple(item.rule_id for item in candidates) == (RULE_ID, RULE_ID)
    assert tuple(item.subject for item in candidates) == (
        "J1: connector supply coverage is not configured",
        "J2: connector supply coverage is not configured",
    )
    assert tuple(item.evidence["mapped_supply_pins"] for item in candidates) == (
        ("J1.2",),
        ("J2.5",),
    )
    assert tuple(item.evidence["assigned_nets"] for item in candidates) == (
        ("J1.2=NODE_ALPHA",),
        ("J2.5=NODE_BETA",),
    )
    assert all(item.evidence["interface_catalog_sha256"] == ("b" * 64,) for item in candidates)
    assert all(
        item.evidence["native_netlist_sha256"] == (NATIVE_NETLIST_SHA256,) for item in candidates
    )
    assert all(
        item.evidence["electrical_requirements_path"] == ("not-configured",) for item in candidates
    )
    assert all("does not infer source direction" in item.message for item in candidates)
    assert all("require supplies to share a net" in item.message for item in candidates)
    assert not connector_supply_coverage_configuration_candidates(
        observed, _missing_configuration(), None
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_stale_pin_mapping_is_excluded_and_valid_peer_stays_visible() -> None:
    observed = connector_supply_role_netlist()
    stale_observed = observed.model_copy(
        update={"nets": {"NODE_ALPHA": ("J1.2",), "NODE_GAMMA": ("J2.5",)}}
    )

    candidates = connector_supply_coverage_configuration_candidates(
        stale_observed,
        _missing_configuration(),
        _coverage(observed),
    )

    assert tuple(item.subject for item in candidates) == (
        "J1: connector supply coverage is not configured",
    )
    assert candidates[0].evidence["mapped_supply_pins"] == ("J1.2",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_fitted_filter_and_authored_open_pin_disposition_are_respected() -> None:
    observed = connector_supply_role_netlist(open_supply=True).model_copy(
        update={"dnp_components": ("J1",)}
    )

    candidates = connector_supply_coverage_configuration_candidates(
        observed,
        _missing_configuration(),
        _coverage_with_open_serial_supply(observed),
    )

    assert candidates == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_authored_power_contract_and_not_applicable_state_suppress_prompt() -> None:
    observed = connector_supply_role_netlist()
    coverage = _coverage(observed)
    configured = PowerConnectivityCoverageConfiguration(
        status="unconfigured",
        electrical_requirements_path="projects/controller/tests/electrical.json",
        electrical_requirements_sha256="c" * 64,
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
        power_connectivity_configured=True,
    )
    not_applicable = PowerConnectivityCoverageConfiguration(
        status="not_applicable",
        electrical_requirements_path="projects/controller/tests/electrical.json",
        electrical_requirements_sha256="c" * 64,
        native_netlist_sha256=NATIVE_NETLIST_SHA256,
        reason="Synthetic control has no connector power interfaces in scope",
    )

    assert not connector_supply_coverage_configuration_candidates(observed, configured, coverage)
    assert not connector_supply_coverage_configuration_candidates(
        observed, not_applicable, coverage
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_order_is_stable_when_native_pin_inventory_is_reordered() -> None:
    observed = connector_supply_role_netlist()
    reordered = observed.model_copy(
        update={
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
        }
    )
    configuration = _missing_configuration()

    expected = connector_supply_coverage_configuration_candidates(
        observed, configuration, _coverage(observed)
    )
    actual = connector_supply_coverage_configuration_candidates(
        reordered, configuration, _coverage(reordered)
    )

    assert actual == expected
