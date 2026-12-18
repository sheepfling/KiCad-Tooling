"""Optional mapped-contact assignment coverage with reviewed open exceptions."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("case", ("connected", "open", "reviewed-open"))
@pytest.mark.parametrize("enabled", (False, True))
def test_mapped_contact_assignment(case: str, enabled: bool) -> None:
    base = uart_peer_netlist()
    nets = dict(base.nets)
    if case != "connected":
        nets.pop("UART1_TX")
    observed = base.model_copy(update={"nets": nets})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic contact assignment",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_mapped_contacts=enabled,
        unconnected_pin_reasons={"1": "Synthetic intentional open"}
        if case == "reviewed-open"
        else {},
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    covered = not enabled or case != "open"
    assert (entry.status == "COVERED") == covered
    assert ("J1.1" in source_matched_connector_pin_evidence(observed, report)) == covered
    if not covered:
        assert any("J1.1 mapped signal requires one native net" in issue for issue in entry.issues)


def test_reviewed_open_cannot_replay_as_connected() -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={"nets": {k: v for k, v in base.nets.items() if k != "UART1_TX"}}
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic open",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_mapped_contacts=True,
        unconnected_pin_reasons={"1": "Synthetic open"},
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    assert "J1.1" in source_matched_connector_pin_evidence(observed, report)
    entries = tuple(
        entry.model_copy(
            update={
                "mapped_pins": tuple(
                    pin.model_copy(update={"nets": ("UART1_TX",)})
                    if pin.component_pin == "J1.1"
                    else pin
                    for pin in entry.mapped_pins
                )
            }
        )
        for entry in report.entries
    )
    altered = report.model_copy(update={"entries": entries})
    assert "J1.1" not in source_matched_connector_pin_evidence(base, altered)


def test_duplicate_same_net_is_not_one_assignment() -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(update={"nets": {**base.nets, "UART1_TX": ("J1.1", "J1.1")}})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic duplicate",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_mapped_contacts=True,
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": uart_header_interface("uart")})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert entry.status == "INCOMPLETE"
    assert any("multiple native net occurrences" in issue for issue in entry.issues)


@pytest.mark.parametrize("dnp", (False, True))
def test_mapped_assignment_requires_fitted_connector(dnp: bool) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(update={"dnp_components": ("J1",) if dnp else ()})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic fitted scope",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_mapped_contacts=True,
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (not dnp)
    assert ("J1.1" in source_matched_connector_pin_evidence(observed, report)) == (not dnp)


@pytest.mark.parametrize("electrical_type", ("passive", "no_connect"))
def test_mapped_assignment_rejects_no_connect_pin_type(electrical_type: str) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(update={"pin_electrical_types": {"J1.1": electrical_type}})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pin type",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_mapped_contacts=True,
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (electrical_type == "passive")
    assert ("J1.1" in source_matched_connector_pin_evidence(observed, report)) == (
        electrical_type == "passive"
    )
