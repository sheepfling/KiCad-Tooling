"""Compare component identity and population independently of connectivity."""

from collections.abc import Mapping
from typing import Literal

from .design_lint_component_identity_models import (
    ComponentIdentityField,
    DesignLintComponentIdentityChange,
    NativeComponentIdentity,
)
from .netlist_contract_models import NetlistContract


def capture_component_identities(observed: NetlistContract) -> dict[str, NativeComponentIdentity]:
    """Retain native component values, footprints, part IDs, symbols and DNP state."""
    dnp = set(observed.dnp_components)
    return {
        ref: NativeComponentIdentity(
            value=component.value,
            footprint=component.footprint,
            part_id=component.part_id,
            symbol=observed.component_symbols.get(ref),
            dnp=ref in dnp,
        )
        for ref, component in sorted(observed.components.items())
    }


def compare_component_identities(
    baseline: Mapping[str, NativeComponentIdentity] | None,
    current: Mapping[str, NativeComponentIdentity] | None,
) -> tuple[DesignLintComponentIdentityChange, ...]:
    """Compare retained native records. Legacy snapshots provide no inventory."""
    if baseline is None or current is None:
        return ()
    changes: list[DesignLintComponentIdentityChange] = []
    fields: tuple[ComponentIdentityField, ...] = ("value", "footprint", "part_id", "symbol", "dnp")
    for ref in sorted(baseline.keys() | current.keys()):
        before, after = baseline.get(ref), current.get(ref)
        kind: Literal["COMPONENT_ADDED", "COMPONENT_REMOVED", "IDENTITY_CHANGED"]
        if before is None:
            kind = "COMPONENT_ADDED"
            changed: tuple[ComponentIdentityField, ...] = ()
        elif after is None:
            kind = "COMPONENT_REMOVED"
            changed = ()
        else:
            kind = "IDENTITY_CHANGED"
            changed = tuple(
                field
                for field in fields
                if getattr(before, field) != getattr(after, field)
                and (field != "symbol" or (before.symbol is not None and after.symbol is not None))
            )
            if not changed:
                continue
        changes.append(
            DesignLintComponentIdentityChange(
                reference=ref, kind=kind, fields_changed=changed, baseline=before, current=after
            )
        )
    return tuple(changes)
