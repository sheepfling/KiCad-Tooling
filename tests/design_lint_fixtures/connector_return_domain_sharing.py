"""Synthetic mapped return-domain coverage."""

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInventoryReview
from tests.design_lint_fixtures.connector_coverage import (
    connector_supply_role_catalog,
    connector_supply_role_netlist,
    connector_supply_role_reviews,
)


def return_domain_catalog(same_domain=False):
    interfaces = connector_supply_role_catalog(
        serial_voltage_domain="signal-return" if same_domain else "chassis-return"
    )
    return {
        key: item.model_copy(
            update={
                "pins": tuple(
                    pin.model_copy(
                        update={
                            "role": "return",
                            "voltage_domain": "signal-return"
                            if key == "usb-power"
                            else pin.voltage_domain,
                        }
                    )
                    for pin in item.pins
                )
            }
        )
        for key, item in interfaces.items()
    }


def return_domain_fixture(common=True, same_domain=False):
    observed = connector_supply_role_netlist(common_supply=common)
    interfaces = return_domain_catalog(same_domain=same_domain)
    coverage = evaluate(
        observed,
        tuple(interfaces),
        connector_supply_role_reviews(),
        interfaces=interfaces,
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="d" * 64,
        inventory_review=ConnectorInventoryReview(basis="Synthetic complete inventory"),
    )
    return observed, coverage
