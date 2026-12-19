"""Immutable copies of native netlist evidence used by reusable lint scans."""

from types import MappingProxyType

from .netlist_contract_models import NetlistContract


def snapshot_netlist(observed: NetlistContract) -> NetlistContract:
    """Copy native mappings so later caller mutations cannot invalidate a scan."""
    return observed.model_copy(
        update={
            "components": MappingProxyType(dict(observed.components)),
            "nets": MappingProxyType({key: tuple(value) for key, value in observed.nets.items()}),
            "unconnected_nets": MappingProxyType(
                {key: tuple(value) for key, value in observed.unconnected_nets.items()}
            ),
            "component_symbols": MappingProxyType(dict(observed.component_symbols)),
            "pin_functions": MappingProxyType(dict(observed.pin_functions)),
            "pin_electrical_types": MappingProxyType(dict(observed.pin_electrical_types)),
            "component_pin_numbers": MappingProxyType(
                {key: tuple(value) for key, value in observed.component_pin_numbers.items()}
            ),
        }
    )
