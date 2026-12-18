"""Reviewed connector groups can require distinct power domains across references."""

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
@pytest.mark.parametrize("grouped", (False, True))
def test_cross_connector_power_domains(joined: bool, grouped: bool) -> None:
    base = uart_header_interface("uart")
    first = base.model_copy(
        update={
            "pins": (*base.pins[:2], base.pins[2].model_copy(update={"voltage_domain": "domain-a"}))
        }
    )
    second = base.model_copy(
        update={
            "id": "other",
            "pins": (
                *base.pins[:2],
                base.pins[2].model_copy(update={"voltage_domain": "domain-b"}),
            ),
        }
    )
    observed = uart_peer_netlist(split_return=not joined)
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=ref,
            disposition="interface",
            basis="Synthetic review",
            interface_id=interface,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_separate_power_domains=True,
            power_domain_comparison_group="group" if grouped else None,
            power_domain_comparison_basis="Synthetic shared scope" if grouped else None,
        )
        for ref, interface in (("J1", "uart"), ("J2", "other"))
    )
    report = evaluate(
        observed,
        ("uart", "other"),
        reviews,
        {"uart": first, "other": second},
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert (report.status == "COMPLETE") == (not joined or not grouped)
    if joined and grouped:
        assert all(
            any("joins reviewed domains" in issue for issue in e.issues) for e in report.entries
        )
    else:
        assert source_matched_connector_pin_evidence(observed, report)


def test_group_requires_explicit_separation_and_basis() -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic review",
            interface_id="uart",
            pin_map={"3": "3"},
            power_domain_comparison_group="group",
        )


def test_group_replay_rejects_changed_peer() -> None:
    base = uart_header_interface("uart")
    first = base.model_copy(
        update={
            "pins": (*base.pins[:2], base.pins[2].model_copy(update={"voltage_domain": "domain-a"}))
        }
    )
    second = base.model_copy(
        update={
            "id": "other",
            "pins": (
                *base.pins[:2],
                base.pins[2].model_copy(update={"voltage_domain": "domain-b"}),
            ),
        }
    )
    observed = uart_peer_netlist(split_return=True)
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=ref,
            disposition="interface",
            basis="Synthetic review",
            interface_id=interface,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_separate_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic scope",
        )
        for ref, interface in (("J1", "uart"), ("J2", "other"))
    )
    report = evaluate(
        observed,
        ("uart", "other"),
        reviews,
        {"uart": first, "other": second},
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert report.status == "COMPLETE"
    assert source_matched_connector_pin_evidence(observed, report)
    changed = observed.model_copy(
        update={
            "nets": {**observed.nets, "OTHER": ()},
            "pin_functions": {**observed.pin_functions, "J2.3": "CHANGED"},
        }
    )
    assert not source_matched_connector_pin_evidence(changed, report)


def test_single_connector_group_is_incomplete() -> None:
    interface = uart_header_interface("uart")
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic review",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_separate_power_domains=True,
        power_domain_comparison_group="group",
        power_domain_comparison_basis="Synthetic scope",
    )
    other = ConnectorInterfaceReview(reference="J2", disposition="not_applicable", basis="Excluded")
    report = evaluate(uart_peer_netlist(), ("uart",), (review, other), {"uart": interface})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert entry.status == "INCOMPLETE"
    assert any("at least two distinct connectors" in issue for issue in entry.issues)
