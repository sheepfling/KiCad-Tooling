"""Bounded role clues for schematic net labels that look like supply rails."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Literal, TypeAlias

from .connector_identity import is_named_supply_function
from .return_nets import is_return_like_net_name

NamedRailRoleClue: TypeAlias = Literal["supply-like", "return-like"]
_SUPPLY_REFERENCE_GROUND = re.compile(r"(?<![A-Z0-9])(?:AVSS|DVSS)(?![A-Z0-9])", re.IGNORECASE)
_SUPPLY_REFERENCE_NAMES = frozenset({"v+", "v-", "vmot"})


def named_rail_role_clue(
    net_name: str,
    *,
    global_power_symbol_names: Sequence[str] = (),
) -> NamedRailRoleClue | None:
    """Classify bounded labels without claiming electrical potential.

    ``COM`` is a return clue only when a verified schematic tree contains a
    global power symbol whose value is exactly ``COM``. A bare COM signal label
    remains ambiguous. Exact ``V+``, ``V-``, and ``VMOT`` net-name leaves are
    supply clues; compound names such as ``VMOT_EN`` remain unclassified.
    """
    if is_named_supply_function(net_name):
        return "supply-like"
    if net_name.rsplit("/", 1)[-1].strip().casefold() in _SUPPLY_REFERENCE_NAMES:
        return "supply-like"
    if net_name == "COM" and "COM" in global_power_symbol_names:
        return "return-like"
    if is_return_like_net_name(net_name) or _SUPPLY_REFERENCE_GROUND.search(net_name) is not None:
        return "return-like"
    return None
