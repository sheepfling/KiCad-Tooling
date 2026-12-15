"""Route synthetic cross-interface connector gate scenarios to serializers."""

from __future__ import annotations

from tests.verify_cross_interface_return_netlist import cross_interface_return_netlist_xml
from tests.verify_cross_interface_vbus_netlist import cross_interface_vbus_netlist_xml


def cross_interface_netlist_xml(scenario: str) -> bytes:
    """Serialize an explicitly supported cross-interface test scenario."""
    if scenario.startswith("three-interface-vbus-"):
        return cross_interface_vbus_netlist_xml(scenario)
    if scenario.startswith("three-interface-return-"):
        return cross_interface_return_netlist_xml(scenario)
    raise ValueError(f"unsupported cross-interface netlist scenario: {scenario}")
