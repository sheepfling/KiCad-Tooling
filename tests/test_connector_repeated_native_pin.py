"""Repeated native assignments cannot establish connector review coverage."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("duplicate", (False, True))
def test_duplicate_native_occurrence_invalidates_default_coverage(duplicate: bool) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={"nets": {**base.nets, "UART1_TX": ("J1.1", "J1.1") if duplicate else ("J1.1",)}}
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic native identity",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (not duplicate)
    assert ("J1.1" in source_matched_connector_pin_evidence(observed, report)) == (not duplicate)
    original = evaluate(
        base,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    assert ("J1.1" in source_matched_connector_pin_evidence(observed, original)) == (not duplicate)
