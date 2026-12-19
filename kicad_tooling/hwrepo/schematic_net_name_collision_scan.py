"""Immutable index of native net-name spelling groups."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .netlist_contract_models import NetlistContract
from .netlist_pins import is_native_unconnected_net_name
from .netlist_snapshot import snapshot_netlist


@dataclass(frozen=True, slots=True)
class NetNameCollisionScan:
    """Index each native electrical name once for candidate validation."""

    observed: NetlistContract
    groups: Mapping[str, tuple[str, ...]] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        groups: dict[str, list[str]] = {}
        for name in observed.nets:
            key = name.strip().casefold()
            if key and not is_native_unconnected_net_name(name):
                groups.setdefault(key, []).append(name)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(
            self,
            "groups",
            MappingProxyType({key: tuple(sorted(names)) for key, names in sorted(groups.items())}),
        )
