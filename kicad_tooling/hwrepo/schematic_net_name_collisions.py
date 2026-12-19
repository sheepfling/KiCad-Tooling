"""Review distinct native net names that differ only in case or surrounding space."""

from __future__ import annotations

from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pins import is_native_unconnected_net_name


def schematic_net_name_collision_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt on distinct native electrical names with the same normalized spelling."""
    groups: dict[str, list[str]] = {}
    for name in observed.nets:
        if not is_native_unconnected_net_name(name) and name.strip():
            groups.setdefault(name.strip().casefold(), []).append(name)
    candidates: list[Candidate] = []
    for key, names in sorted(groups.items()):
        if len(names) < 2:
            continue
        ordered = tuple(sorted(names))
        candidates.append(
            Candidate(
                rule_id="schematic.net_name_spelling_collision",
                subject=f"net name spelling: {key}",
                message=(
                    "Distinct native electrical nets have names that differ only in case or "
                    "surrounding whitespace. Review whether the separation is intentional. "
                    "The names alone do not establish that the nets should be joined."
                ),
                evidence={f"net:{name}": tuple(sorted(observed.nets[name])) for name in ordered},
            )
        )
    return tuple(candidates)
