"""Collect connector-only I2C endpoint coverage for pull-up requirements."""

from __future__ import annotations

from collections import defaultdict

from .i2c_connector_signal_endpoints import i2c_connector_signal_endpoints
from .i2c_pullup_models import I2cPullupAnalysis, I2cPullupConnectorCoverageEntry
from .i2c_pullup_voltage_models import I2cPullupVoltageCoverageEntry
from .netlist_contract_models import NetlistContract


def i2c_pullup_connector_coverage_entries(
    observed: NetlistContract,
    *,
    spec: I2cPullupAnalysis | None,
    voltage_entries: tuple[I2cPullupVoltageCoverageEntry, ...],
) -> tuple[I2cPullupConnectorCoverageEntry, ...]:
    """Capture complete connector pairs not already covered through U/IC pins.

    Native function, type, inventory, and net-assignment evidence must identify
    both connector lines uniquely. A project bus ID is recorded only when one
    exact ordered requirement matches; this only suppresses the coverage prompt
    and does not certify the separate electrical checks.
    """
    represented_pairs = {
        (entry.sda_net.casefold(), entry.scl_net.casefold()) for entry in voltage_entries
    }
    connector_pins: dict[tuple[str, str], set[str]] = defaultdict(set)
    net_names: dict[tuple[str, str], tuple[str, str]] = {}
    for endpoint in i2c_connector_signal_endpoints(observed):
        key = (endpoint.sda_net.casefold(), endpoint.scl_net.casefold())
        if key in represented_pairs:
            continue
        net_names.setdefault(key, (endpoint.sda_net, endpoint.scl_net))
        connector_pins[key].update((endpoint.sda_pin, endpoint.scl_pin))

    buses = () if spec is None else spec.buses
    entries: list[I2cPullupConnectorCoverageEntry] = []
    for key in sorted(connector_pins):
        sda_net, scl_net = net_names[key]
        matching = [
            bus
            for bus in buses
            if bus.sda.net.casefold() == key[0] and bus.scl.net.casefold() == key[1]
        ]
        entries.append(
            I2cPullupConnectorCoverageEntry(
                sda_net=sda_net,
                scl_net=scl_net,
                endpoint_pins=tuple(
                    sorted(connector_pins[key], key=lambda item: (item.casefold(), item))
                ),
                bus_id=matching[0].id if len(matching) == 1 else None,
            )
        )
    return tuple(entries)
