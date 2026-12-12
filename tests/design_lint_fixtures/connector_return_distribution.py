"""Synthetic authored inputs for connector return-distribution lint."""

from __future__ import annotations

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_peer_pin_models import ConnectorPinRole
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from kicad_tooling.hwrepo.models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    InterfacePin,
    InterfaceRecord,
    NetlistContract,
)


def distribution_map(
    *, minimum_signal_pin_count: int = 4, maximum_signal_to_return_ratio: float = 3.0
) -> ConnectorReturnDistributionMap:
    """Build a project-authored threshold for one synthetic interface."""
    return ConnectorReturnDistributionMap(
        requirements=(
            ConnectorReturnDistributionRequirement(
                id="external-link",
                interface_id="synthetic-link",
                minimum_signal_pin_count=minimum_signal_pin_count,
                maximum_signal_to_return_ratio=maximum_signal_to_return_ratio,
                basis="Synthetic reviewed interface contact-allocation requirement",
            ),
        )
    )


def observed_link(
    roles: tuple[ConnectorPinRole | None, ...], *, shared_returns: bool = False
) -> NetlistContract:
    """Build a one-connector typed netlist with deterministic net membership."""
    nets: dict[str, tuple[str, ...]] = {}
    return_pins: list[str] = []
    for number, role in enumerate(roles, start=1):
        pin = f"J1.{number}"
        if role == "return":
            return_pins.append(pin)
            if shared_returns:
                continue
        nets[f"NET_{number:02d}"] = (pin,)
    if shared_returns and return_pins:
        nets["RETURN"] = tuple(return_pins)
    return NetlistContract(
        components={},
        nets=nets,
        component_symbols={"J1": "Synthetic:ExternalPort"},
        component_pin_numbers={"J1": tuple(str(number) for number in range(1, len(roles) + 1))},
        pin_functions={
            f"J1.{number}": (
                f"SIG{number}"
                if role == "signal"
                else "GND"
                if role == "return"
                else "VCC"
                if role == "supply"
                else "SHIELD"
                if role == "shield"
                else f"PIN{number}"
            )
            for number, role in enumerate(roles, start=1)
        },
    )


def interface_record(roles: tuple[ConnectorPinRole | None, ...]) -> InterfaceRecord:
    """Build the independently authored role map for one synthetic connector."""
    return InterfaceRecord(
        id="synthetic-link",
        revision="synthetic-1",
        pins=tuple(
            InterfacePin(
                number=str(number),
                signal=f"contact-{number}",
                role=role,
                direction="bidirectional",
                voltage_domain="synthetic-domain",
                mating="synthetic peer",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for number, role in enumerate(roles, start=1)
        ),
    )


def connector_coverage(
    roles: tuple[ConnectorPinRole | None, ...],
    *,
    observed: NetlistContract | None = None,
    omit_interface_pin: str | None = None,
):
    """Map one typed connector netlist to the synthetic interface catalog."""
    record = interface_record(roles)
    pin_map = {pin.number: pin.number for pin in record.pins if pin.number != omit_interface_pin}
    return evaluate_connector_coverage(
        observed or observed_link(roles),
        ("synthetic-link",),
        (
            ConnectorInterfaceReview(
                reference="J1",
                disposition="interface",
                basis="Synthetic reviewed interface mapping",
                interface_id="synthetic-link",
                pin_map=pin_map,
            ),
        ),
        interfaces={"synthetic-link": record},
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="f" * 64,
        inventory_review=ConnectorInventoryReview(
            basis="Synthetic review covered the complete connector inventory"
        ),
    )
