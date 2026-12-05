"""Shared synthetic source-matched connector-interface coverage builders."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.connector_peer_pin_models import ConnectorPinRole
from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.discovery import load_registry
from kicad_tooling.hwrepo.models import (
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
    NetlistContract,
    ProjectManifest,
)

CATALOG_SHA256 = "b" * 64
INTERFACE_ID = "synthetic-connector-interface"


def interface_record(
    *, target_role: ConnectorPinRole = "signal", target_signal_override: str | None = None
) -> InterfaceRecord:
    role_fields = {
        "signal": ("UART_RX", "input", "logic-3v3", "UART_TX"),
        "return": ("SIGNAL_RETURN", "passive", "signal-return", "SIGNAL_RETURN"),
        "supply": ("SUPPLY", "passive", "logic-supply", "SUPPLY"),
        "shield": ("CHASSIS_SHIELD", "passive", "chassis", "CHASSIS_BOND"),
        "other": ("OTHER", "passive", "unspecified", "OTHER"),
    }
    target_signal, direction, voltage_domain, mating = role_fields[target_role]
    if target_role == "signal" and target_signal_override is not None:
        target_signal = target_signal_override.strip()
        mating = target_signal
    return InterfaceRecord(
        id=INTERFACE_ID,
        revision="synthetic-1",
        pins=(
            InterfacePin(
                number="1",
                signal="UART_TX",
                role="signal",
                direction="output",
                voltage_domain="logic-3v3",
                mating="UART_RX",
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
            InterfacePin(
                number="2",
                signal=target_signal,
                role=target_role,
                direction=direction,
                voltage_domain=voltage_domain,
                mating=mating,
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
            InterfacePin(
                number="3",
                signal="SIGNAL_RETURN",
                role="return",
                direction="passive",
                voltage_domain="signal-return",
                mating="SIGNAL_RETURN",
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
        ),
    )


def interface_coverage(
    source: NetlistContract,
    *,
    target_role: ConnectorPinRole = "signal",
    target_signal: str | None = None,
    unconnected_reason: str | None = None,
    pin_numbers: tuple[str, ...] = ("1", "2", "3"),
) -> ConnectorCoverageReport:
    interface = interface_record(target_role=target_role, target_signal_override=target_signal)
    interface = interface.model_copy(
        update={"pins": tuple(pin for pin in interface.pins if str(pin.number) in pin_numbers)}
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic independently reviewed connector pinout",
        interface_id=interface.id,
        pin_map={number: number for number in pin_numbers},
        unconnected_pin_reasons=({} if unconnected_reason is None else {"2": unconnected_reason}),
    )
    return evaluate_connector_coverage(
        source,
        (interface.id,),
        (review,),
        interfaces={interface.id: interface},
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256=CATALOG_SHA256,
        inventory_review=ConnectorInventoryReview(
            basis="Synthetic review covered the complete connector inventory"
        ),
    )


def install_synthetic_connector_interface_map(
    root: Path,
    manifest_path: Path,
    connector_pins: Mapping[str, tuple[str, ...]],
    *,
    interface_id: str,
    basis: str,
    role: ConnectorPinRole,
    revision: str = "synthetic-1",
    unconnected_reasons: Mapping[str, Mapping[str, str]] | None = None,
) -> str:
    """Install one complete synthetic connector map in a disposable checkout."""
    role_fields = {
        "signal": ("SIGNAL", "input", "logic-signal", "SIGNAL"),
        "return": ("GND", "passive", "signal-return", "GND"),
        "supply": ("SUPPLY", "passive", "logic-supply", "SUPPLY"),
        "shield": ("CHASSIS_SHIELD", "passive", "chassis", "CHASSIS_BOND"),
        "other": ("OTHER", "passive", "unspecified", "OTHER"),
    }
    signal, direction, voltage_domain, mating = role_fields[role]
    catalog_relative = load_registry(root).catalogs.interfaces
    catalog_path = repo_path(root, catalog_relative)
    catalog = read_model(catalog_path, InterfacesCatalog)
    pin_numbers = sorted({number for numbers in connector_pins.values() for number in numbers})
    interface = InterfaceRecord(
        id=interface_id,
        revision=revision,
        pins=tuple(
            InterfacePin(
                number=number,
                signal=signal,
                role=role,
                direction=direction,
                voltage_domain=voltage_domain,
                mating=mating,
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for number in pin_numbers
        ),
    )
    write_model(
        catalog_path,
        catalog.model_copy(update={"interfaces": (*catalog.interfaces, interface)}),
    )
    manifest = read_model(manifest_path, ProjectManifest)
    reasons_by_reference = {} if unconnected_reasons is None else unconnected_reasons
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis=basis,
            interface_id=interface_id,
            pin_map={number: number for number in numbers},
            unconnected_pin_reasons=dict(reasons_by_reference.get(reference, {})),
        )
        for reference, numbers in sorted(connector_pins.items())
    )
    review_references = {item.reference.casefold() for item in reviews}
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(dict.fromkeys((*manifest.interfaces, interface_id))),
                "connector_reviews": tuple(
                    item
                    for item in manifest.connector_reviews
                    if item.reference.casefold() not in review_references
                )
                + reviews,
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic fixture connector inventory is complete"
                ),
            }
        ),
    )
    return catalog_relative
