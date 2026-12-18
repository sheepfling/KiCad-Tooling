"""Check compatibility of authored shared connector net groups."""

from collections import defaultdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .connector_return_distribution_models import ConnectorReturnDistributionRequirement


def validate_shared_net_policies(
    requirements: tuple["ConnectorReturnDistributionRequirement", ...],
) -> None:
    """Reject groups whose explicitly constrained common nets cannot intersect."""
    scopes: dict[tuple[str, str, str], list[set[str]]] = defaultdict(list)
    for requirement in requirements:
        for role, enabled, group, allowed, required, minimums in (
            (
                "return",
                requirement.require_shared_return_net,
                requirement.shared_return_group,
                requirement.allowed_return_nets,
                requirement.required_return_pin_nets,
                requirement.minimum_return_pins_by_net,
            ),
            (
                "supply",
                requirement.require_shared_supply_net,
                requirement.shared_supply_group,
                requirement.allowed_supply_nets,
                requirement.required_supply_pin_nets,
                requirement.minimum_supply_pins_by_net,
            ),
        ):
            if not enabled:
                continue
            # Return groups may exclude below-scope interfaces at scan time.
            # Their constraints cannot make the whole authored group impossible.
            if role == "return" and not requirement.include_below_scope_in_shared_return:
                continue
            key = (
                role,
                "group" if group else "interface",
                (group or requirement.interface_id).casefold(),
            )
            if allowed:
                scopes[key].append(set(allowed))
            # Exact assignments and per-net minima each constrain the common net.
            scopes[key].extend({net} for net in (*required.values(), *minimums))
    for (role, _, group), constraints in scopes.items():
        if constraints and not constraints[0].intersection(*constraints[1:]):
            raise ValueError(f"Shared {role} group {group!r} has incompatible reviewed nets")
