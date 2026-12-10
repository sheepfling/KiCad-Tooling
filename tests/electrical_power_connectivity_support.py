"""Synthetic power-connectivity contract fixtures."""

from __future__ import annotations

from typing import Literal

from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
    NetlistContract,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)


def power_connectivity_requirement(
    *,
    source_selection: Literal["all", "any"] = "all",
    connector_supply_scope: Literal["all_reviewed_connector_supply_pins"] | None = None,
) -> PowerConnectivityAnalysis:
    source_endpoints = (
        PowerPinEndpointRequirement(
            id="barrel-input",
            reference="J40",
            symbol="Synthetic:PowerInput",
            footprint="Connector_BarrelJack:BarrelJack_Horizontal",
            pins=("J40.1",),
        ),
        PowerPinEndpointRequirement(
            id="terminal-input",
            reference="J41",
            symbol="Synthetic:PowerInput",
            footprint="Connector_Generic:Conn_01x02",
            pins=("J41.1",),
        ),
    )
    return PowerConnectivityAnalysis(
        basis="Synthetic reviewed source and load pin map",
        connector_supply_scope=connector_supply_scope,
        rails=(
            PowerConnectivityRailRequirement(
                id="supply",
                basis="Reviewed unregulated input rail",
                net="VIN_IN",
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="approved-inputs",
                        basis=(
                            "All approved input connectors are populated"
                            if source_selection == "all"
                            else "At least one approved input connector is populated"
                        ),
                        selection=source_selection,
                        endpoints=source_endpoints,
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="load",
                        basis="Budgeted input load includes regulator and monitor pins",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="regulator",
                                reference="U40",
                                symbol="Synthetic:PowerRegulator",
                                footprint="Package_SO:SOIC-8",
                                pins=("U40.1",),
                            ),
                            PowerPinEndpointRequirement(
                                id="monitor",
                                reference="U41",
                                symbol="Synthetic:VoltageMonitor",
                                footprint="Package_SOT:SOT-23-5",
                                pins=("U41.1",),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )


def power_connectivity_netlist(
    *,
    fault: Literal[
        "source-wrong-net",
        "load-wrong-net",
        "source-dnp",
        "all-sources-dnp",
        "source-identity-wrong",
    ]
    | None = None,
) -> NetlistContract:
    components = {
        "J40": ComponentContract(
            value="Synthetic barrel input", footprint="Connector_BarrelJack:BarrelJack_Horizontal"
        ),
        "J41": ComponentContract(
            value="Synthetic terminal input", footprint="Connector_Generic:Conn_01x02"
        ),
        "U40": ComponentContract(value="Synthetic regulator", footprint="Package_SO:SOIC-8"),
        "U41": ComponentContract(value="Synthetic monitor", footprint="Package_SOT:SOT-23-5"),
    }
    symbols = {
        "J40": "Synthetic:PowerInput",
        "J41": "Synthetic:PowerInput",
        "U40": "Synthetic:PowerRegulator",
        "U41": "Synthetic:VoltageMonitor",
    }
    assignments = {
        "J40.1": "VIN_IN",
        "J41.1": "VIN_IN",
        "U40.1": "VIN_IN",
        "U41.1": "VIN_IN",
    }
    dnp: set[str] = set()
    if fault == "source-wrong-net":
        assignments["J40.1"] = "WRONG_INPUT"
    elif fault == "load-wrong-net":
        assignments["U40.1"] = "WRONG_INPUT"
    elif fault == "source-dnp":
        dnp.add("J40")
    elif fault == "all-sources-dnp":
        dnp.update(("J40", "J41"))
    elif fault == "source-identity-wrong":
        symbols["J40"] = "Synthetic:DifferentConnector"
    nets: dict[str, list[str]] = {}
    for pin, net in assignments.items():
        nets.setdefault(net, []).append(pin)
    return NetlistContract(
        components=components,
        nets={net: tuple(sorted(pins)) for net, pins in nets.items()},
        dnp_components=tuple(sorted(dnp)),
        component_symbols=symbols,
        pin_functions={pin: pin.rsplit(".", 1)[1] for pin in assignments},
        component_pin_numbers={reference: ("1",) for reference in components},
    )


def connector_supply_coverage(
    supplies: tuple[tuple[str, str | None, str | None], ...],
    *,
    status: Literal["COMPLETE", "INCOMPLETE"] = "COMPLETE",
) -> ConnectorCoverageReport:
    """Build source-identified synthetic supply-role connector coverage."""
    grouped: dict[str, list[ConnectorMappedPinEvidence]] = {}
    for pin, net, unconnected_reason in supplies:
        reference, number = pin.rsplit(".", 1)
        grouped.setdefault(reference, []).append(
            ConnectorMappedPinEvidence(
                interface_pin_number=number,
                interface_signal="SUPPLY",
                component_pin=pin,
                role="supply",
                voltage_domain="synthetic-supply",
                unconnected_reason=unconnected_reason,
                nets=() if net is None else (net,),
            )
        )
    return ConnectorCoverageReport(
        status=status,
        scope="Synthetic reviewed connector inventory",
        netlist_sha256="a" * 64,
        project_manifest_sha256="b" * 64,
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="c" * 64,
        inventory_review_basis="Synthetic assembly connector inventory was reviewed.",
        entries=tuple(
            ConnectorCoverageEntry(
                reference=reference,
                status="COVERED",
                interface_id="synthetic-supply",
                basis="Synthetic supply-role pin map.",
                mapped_pins=tuple(pins),
            )
            for reference, pins in sorted(grouped.items())
        ),
    )
