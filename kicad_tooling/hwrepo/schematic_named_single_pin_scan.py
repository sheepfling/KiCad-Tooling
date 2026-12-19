"""Index reliable fitted physical pins on explicitly named singleton nets."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pins import is_native_unconnected_net_name
from .netlist_snapshot import snapshot_netlist


@dataclass(frozen=True, slots=True)
class NamedSinglePinScan:
    observed: NetlistContract
    members: Mapping[str, tuple[str, str]] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
        dnp = {reference.casefold() for reference in observed.dnp_components}
        symbols = {
            reference.casefold(): symbol for reference, symbol in observed.component_symbols.items()
        }
        members: dict[str, tuple[str, str]] = {}
        for net, pins in sorted(observed.nets.items()):
            name = net.rsplit("/", 1)[-1].strip().casefold()
            if (
                len(pins) != 1
                or not name
                or name.startswith("net-(")
                or is_native_unconnected_net_name(net)
            ):
                continue
            (pin,) = pins
            reference, separator, _ = pin.rpartition(".")
            symbol = symbols.get(reference.casefold())
            if (
                separator
                and symbol
                and not symbol.casefold().startswith("power:")
                and reference.casefold() not in dnp
                and reliable.get(pin.casefold()) == net
            ):
                members[net] = (pin, symbol)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "members", MappingProxyType(members))
