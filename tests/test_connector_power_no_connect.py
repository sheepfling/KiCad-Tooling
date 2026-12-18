"""Native no-connect pin types cannot establish reviewed power connectivity."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    inventory_review,
    uart_header_interface,
    uart_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("enabled", (False, True))
@pytest.mark.parametrize("no_connect", (False, True))
def test_power_contact_native_no_connect(enabled: bool, no_connect: bool) -> None:
    observed = uart_peer_netlist().model_copy(
        update={"pin_electrical_types": {"J1.3": "no_connect" if no_connect else "passive"}}
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic return",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_power_roles=enabled,
    )
    other = ConnectorInterfaceReview(reference="J2", disposition="not_applicable", basis="Excluded")
    report = evaluate(
        observed,
        ("uart",),
        (review, other),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (not (enabled and no_connect))
    if enabled and no_connect:
        assert any("native no-connect electrical type" in issue for issue in entry.issues)
        assert not source_matched_connector_pin_evidence(observed, report)
