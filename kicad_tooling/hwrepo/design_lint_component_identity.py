"""Compare component identity and population independently of connectivity."""

from collections.abc import Mapping
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index
from .design_lint_component_identity_models import (
    ComponentIdentityField,
    DesignLintComponentIdentityChange,
    NativeComponentIdentity,
)
from .netlist_contract_models import NetlistContract


def capture_component_identities(
    observed: NetlistContract,
) -> dict[str, NativeComponentIdentity] | None:
    """Retain identities only when native component and population keys are unambiguous."""
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    if (
        len(components) != len(observed.components)
        or len(symbols) != len(observed.component_symbols)
        or len(dnp) != len(observed.dnp_components)
        or not dnp <= components.keys()
        or not symbols.keys() <= components.keys()
    ):
        return None
    return {
        ref: NativeComponentIdentity(
            value=component.value,
            footprint=component.footprint,
            part_id=component.part_id,
            symbol=symbols.get(ref.casefold()),
            dnp=ref.casefold() in dnp,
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
    before_by_key = casefolded_unique_index(baseline)
    after_by_key = casefolded_unique_index(current)
    if len(before_by_key) != len(baseline) or len(after_by_key) != len(current):
        return ()
    display_refs = {ref.casefold(): ref for ref in (*baseline, *current)}
    changes: list[DesignLintComponentIdentityChange] = []
    fields: tuple[ComponentIdentityField, ...] = ("value", "footprint", "part_id", "symbol", "dnp")
    for key in sorted(before_by_key.keys() | after_by_key.keys()):
        ref = display_refs[key]
        before, after = before_by_key.get(key), after_by_key.get(key)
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


def component_identity_keys_are_unique(identities: Mapping[str, NativeComponentIdentity]) -> bool:
    """Check retained references before comparing component identities."""
    return len(casefolded_unique_index(identities)) == len(identities)
