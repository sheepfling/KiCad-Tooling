"""Reviewed supply and return roles can require separation across connectors."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    inventory_review,
    uart_header_interface,
    uart_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("joined", (False, True))
@pytest.mark.parametrize("enabled", (False, True))
def test_cross_connector_supply_return_separation(joined: bool, enabled: bool) -> None:
    first = uart_header_interface("first")
    second = uart_header_interface("second")
    first = first.model_copy(
        update={"pins": (first.pins[0].model_copy(update={"role": "supply"}), *first.pins[1:])}
    )
    observed = uart_peer_netlist()
    nets = dict(observed.nets)
    if joined:
        nets["GND"] = (*nets["GND"], "J1.1")
        nets.pop("UART1_TX")
    observed = observed.model_copy(update={"nets": nets})
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=ref,
            disposition="interface",
            basis="Synthetic power separation",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_separate_power_roles=enabled,
            power_domain_comparison_group="group" if enabled else None,
            power_domain_comparison_basis="Synthetic scope" if enabled else None,
            power_domain_group_members=("J1", "J2") if enabled else (),
        )
        for ref, name in (("J1", "first"), ("J2", "second"))
    )
    report = evaluate(
        observed,
        ("first", "second"),
        reviews,
        {"first": first, "second": second},
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert (report.status == "COMPLETE") == (not enabled or not joined)
    if enabled and joined:
        assert all(
            any("share native net GND" in issue for issue in e.issues) for e in report.entries
        )
        assert not source_matched_connector_pin_evidence(observed, report)


def test_group_role_separation_requires_scope() -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic",
            interface_id="first",
            pin_map={"1": "1"},
            require_group_separate_power_roles=True,
        )
