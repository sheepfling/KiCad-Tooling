"""Find fitted supported two-pin fuses whose schematic pins share one net."""

from __future__ import annotations

from .component_role_models import ComponentRoleMap
from .netlist_contract_models import NetlistContract
from .two_pin_components import TwoPinComponentOnSameNet, two_pin_components_on_same_net


def two_pin_fuses_on_same_net(
    observed: NetlistContract,
    component_role_map: ComponentRoleMap | None = None,
) -> tuple[TwoPinComponentOnSameNet, ...]:
    """Return exact native or project-mapped fuse review candidates."""
    return tuple(
        item
        for item in two_pin_components_on_same_net(observed, component_role_map)
        if item.kind in {"fuse", "polyfuse"}
    )
