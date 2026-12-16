"""Synthetic cross-connector return source and independently mapped roles."""

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.models import InterfacePin, InterfaceRecord, NetlistContract


def cross_return_source() -> NetlistContract:
    return NetlistContract(
        components={},
        nets={"RETURN_A": ("J1.1",), "RETURN_B": ("J2.9",)},
        component_symbols={"J1": "Synthetic:PortA", "J2": "Synthetic:PortB"},
        component_pin_numbers={"J1": ("1",), "J2": ("9",)},
        pin_functions={"J1.1": "REFERENCE_A", "J2.9": "REFERENCE_B"},
    )


def cross_return_coverage(
    source: NetlistContract, *, separate: bool = False, scopes: bool = False
) -> ConnectorCoverageReport:
    interfaces: dict[str, InterfaceRecord] = {}
    reviews: list[ConnectorInterfaceReview] = []
    for ref, number in (("J1", "1"), ("J2", "9")):
        interface = InterfaceRecord(
            id=f"port-{ref}",
            revision="synthetic-1",
            pins=(
                InterfacePin(
                    number=number,
                    signal="RETURN",
                    role="return",
                    direction="passive",
                    voltage_domain=f"return-{ref}" if separate else "signal-return",
                    mating="RETURN",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                ),
            ),
        )
        interfaces[interface.id] = interface
        reviews.append(
            ConnectorInterfaceReview(
                reference=ref,
                disposition="interface",
                basis="Synthetic reviewed pinout",
                interface_id=interface.id,
                pin_map={number: number},
                return_comparison_group=f"group-{ref}" if scopes else None,
                return_comparison_basis="Synthetic separate scope" if scopes else None,
            )
        )
    return evaluate_coverage(
        source,
        tuple(interfaces),
        tuple(reviews),
        interfaces=interfaces,
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="c" * 64,
        inventory_review=ConnectorInventoryReview(basis="Synthetic complete inventory"),
    )
