"""Reviewed common power domains span connector references only when requested."""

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


@pytest.mark.parametrize("split", (False, True))
@pytest.mark.parametrize("enabled", (False, True))
def test_group_common_return(split: bool, enabled: bool) -> None:
    observed = uart_peer_netlist(split_return=split)
    interfaces = {name: uart_header_interface(name) for name in ("first", "second")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic common return",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=enabled,
            power_domain_comparison_group="group" if enabled else None,
            power_domain_comparison_basis="Synthetic scope" if enabled else None,
        )
        for reference, name in (("J1", "first"), ("J2", "second"))
    )
    report = evaluate(
        observed,
        tuple(interfaces),
        reviews,
        interfaces,
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert (report.status == "COMPLETE") == (not enabled or not split)
    if enabled and split:
        assert all(any("spans native nets" in issue for issue in e.issues) for e in report.entries)
        assert not source_matched_connector_pin_evidence(observed, report)
    else:
        assert source_matched_connector_pin_evidence(observed, report)


def test_group_common_requires_scope_and_consistent_policy() -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic",
            interface_id="first",
            pin_map={"3": "3"},
            require_group_common_power_domains=True,
        )
    interfaces = {name: uart_header_interface(name) for name in ("first", "second")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=enabled,
            require_separate_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic scope",
        )
        for reference, name, enabled in (("J1", "first", True), ("J2", "second", False))
    )
    report = evaluate(uart_peer_netlist(), tuple(interfaces), reviews, interfaces)
    assert all(
        any("consistent group policies" in issue for issue in e.issues) for e in report.entries
    )


def test_common_group_requires_shared_domain() -> None:
    first = uart_header_interface("first")
    second = uart_header_interface("second")
    second = second.model_copy(
        update={
            "pins": (
                *second.pins[:2],
                second.pins[2].model_copy(update={"voltage_domain": "other-return"}),
            )
        }
    )
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=ref,
            disposition="interface",
            basis="Synthetic",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic scope",
        )
        for ref, name in (("J1", "first"), ("J2", "second"))
    )
    report = evaluate(
        uart_peer_netlist(split_return=True),
        ("first", "second"),
        reviews,
        {"first": first, "second": second},
    )
    assert all(
        any("requires a shared role and domain" in issue for issue in e.issues)
        for e in report.entries
    )


def test_missing_group_member_invalidates_remaining_coverage() -> None:
    interfaces = {name: uart_header_interface(name) for name in ("first", "second", "third")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic common return",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic shared scope",
        )
        for reference, name in (("J1", "first"), ("J2", "second"), ("J3", "third"))
    )
    observed = uart_peer_netlist()
    report = evaluate(
        observed,
        tuple(interfaces),
        reviews,
        interfaces,
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert report.status == "INCOMPLETE"
    assert all(
        entry.status != "COVERED"
        for entry in report.entries
        if entry.reference in {"J1", "J2", "J3"}
    )
    assert not source_matched_connector_pin_evidence(observed, report)


@pytest.mark.parametrize("dnp", ("J1", "J2"))
def test_group_common_requires_fitted_connectors(dnp: str) -> None:
    observed = uart_peer_netlist().model_copy(update={"dnp_components": (dnp,)})
    interfaces = {name: uart_header_interface(name) for name in ("first", "second")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic fitted return",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic shared scope",
        )
        for reference, name in (("J1", "first"), ("J2", "second"))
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
    assert any("fitted connector" in issue for e in report.entries for issue in e.issues)
    assert not source_matched_connector_pin_evidence(observed, report)


def test_group_replay_rechecks_common_domains() -> None:
    interfaces = {name: uart_header_interface(name) for name in ("first", "second")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic common return",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic shared scope",
        )
        for reference, name in (("J1", "first"), ("J2", "second"))
    )
    original = evaluate(
        uart_peer_netlist(),
        tuple(interfaces),
        reviews,
        interfaces,
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    changed = uart_peer_netlist(split_return=True)
    entries = tuple(
        entry.model_copy(
            update={
                "mapped_pins": tuple(
                    pin.model_copy(update={"nets": ("UART2_RETURN",)})
                    if pin.component_pin == "J2.3"
                    else pin
                    for pin in entry.mapped_pins
                )
            }
        )
        for entry in original.entries
    )
    replay = original.model_copy(update={"entries": entries})
    assert replay.status == "COMPLETE"
    assert not source_matched_connector_pin_evidence(changed, replay)
