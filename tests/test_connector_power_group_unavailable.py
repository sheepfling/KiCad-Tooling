"""Unavailable connector evidence must retain reviewed power group scope."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    inventory_review,
    uart_header_interface,
    uart_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("missing_symbol", (False, True))
def test_unavailable_third_connector_invalidates_group(missing_symbol: bool) -> None:
    observed = uart_peer_netlist()
    observed = observed.model_copy(
        update={
            "components": {"J3": ComponentContract(value="Synthetic", footprint="Synthetic:Port")}
            if missing_symbol
            else {},
        }
    )
    interfaces = {name: uart_header_interface(name) for name in ("first", "second", "third")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic group",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic",
        )
        for reference, name in (("J1", "first"), ("J2", "second"), ("J3", "third"))
    )
    report = evaluate(
        observed,
        tuple(interfaces),
        reviews,
        interfaces,
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert report.status == "INCOMPLETE"
    assert all(entry.status != "COVERED" for entry in report.entries)
    assert all(entry.power_domain_comparison_group == "group" for entry in report.entries)
    assert not source_matched_connector_pin_evidence(observed, report)


@pytest.mark.parametrize("reverse", (False, True))
def test_duplicate_third_connector_invalidates_group(reverse: bool) -> None:
    observed = uart_peer_netlist()
    interfaces = {name: uart_header_interface(name) for name in ("first", "second", "third")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic group",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic",
        )
        for reference, name in (("J1", "first"), ("J2", "second"), ("J3", "third"))
    )
    duplicate = reviews[-1].model_copy(
        update={"reference": "j3", "power_domain_comparison_group": "other"}
    )
    reviews = (duplicate, *reviews) if reverse else (*reviews, duplicate)
    report = evaluate(
        observed,
        tuple(interfaces),
        reviews,
        interfaces,
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert report.status == "INCOMPLETE"
    assert all(entry.status != "COVERED" for entry in report.entries)
    assert not source_matched_connector_pin_evidence(observed, report)
