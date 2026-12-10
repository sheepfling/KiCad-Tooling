"""Resolve project-authored roles for exact custom component identities."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TypedDict

from .component_role_models import ComponentRoleBinding, ComponentRoleMap
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class ComponentRoleResolution:
    """Exact mapped component identities and any stale project declarations."""

    by_reference: Mapping[str, ComponentRoleBinding]
    issues: tuple[str, ...]
    role_map_sha256: Digest | None = None
    netlist_sha256: Digest | None = None
    observed: NetlistContract | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "by_reference", MappingProxyType(dict(self.by_reference)))
        object.__setattr__(self, "issues", tuple(self.issues))

    def require_source(
        self,
        observed: NetlistContract,
        role_map: ComponentRoleMap | None,
        netlist_sha256: Digest | None,
    ) -> None:
        """Reject reuse against a different netlist or authored role map."""
        if self.observed is None:
            raise ValueError("Component role resolution must retain its observed netlist")
        if self.observed != observed:
            raise ValueError("Component role resolution must match its observed netlist")
        if self.netlist_sha256 != netlist_sha256:
            raise ValueError("Component role resolution must match the candidate netlist source")
        if self.role_map_sha256 != component_role_map_sha256(role_map):
            raise ValueError("Component role resolution must match the current authored role map")


class ComponentRoleBindingReportFields(TypedDict):
    """Named report fields projected from one authored component-role binding."""

    classified_role: tuple[str, ...]
    role_part_id: tuple[str, ...]
    role_symbol: tuple[str, ...]
    role_footprint: tuple[str, ...]
    role_pin_inventory: tuple[str, ...]
    role_basis: tuple[str, ...]
    role_binding_sha256: tuple[str, ...]


def component_role_binding_digest(binding: ComponentRoleBinding) -> str:
    """Return a stable digest for the complete reviewed identity and basis."""
    payload = binding.model_dump(mode="json")
    payload["pins"] = sorted(
        payload["pins"], key=lambda item: (item["number"].casefold(), item["number"])
    )
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def component_role_map_sha256(role_map: ComponentRoleMap | None) -> Digest | None:
    """Hash the exact validated project-owned component-role map."""
    if role_map is None:
        return None
    return hashlib.sha256(role_map.model_dump_json().encode("utf-8")).hexdigest()


def component_role_binding_report_fields(
    binding: ComponentRoleBinding,
) -> ComponentRoleBindingReportFields:
    """Project the exact authored role identity into named report fields."""
    pins = tuple(
        f"{pin.number}={pin.function}/{pin.electrical_type}"
        for pin in sorted(binding.pins, key=lambda item: (item.number.casefold(), item.number))
    )
    return {
        "classified_role": (binding.role,),
        "role_part_id": (binding.part_id,),
        "role_symbol": (binding.symbol,),
        "role_footprint": (binding.footprint,),
        "role_pin_inventory": pins,
        "role_basis": (binding.basis,),
        "role_binding_sha256": (component_role_binding_digest(binding),),
    }


def resolve_component_role_map(
    observed: NetlistContract,
    role_map: ComponentRoleMap | None,
    *,
    netlist_sha256: Digest | None = None,
) -> ComponentRoleResolution:
    """Resolve only exact project-authored part, symbol, footprint and pin identities."""
    if role_map is None:
        return ComponentRoleResolution(
            by_reference={},
            issues=(),
            role_map_sha256=None,
            netlist_sha256=netlist_sha256,
            observed=observed,
        )

    components = {reference.casefold(): item for reference, item in observed.components.items()}
    references_by_part_id: dict[str, list[str]] = {}
    for reference, component in observed.components.items():
        if component.part_id is not None:
            references_by_part_id.setdefault(component.part_id, []).append(reference)
    symbols = {
        reference.casefold(): value for reference, value in observed.component_symbols.items()
    }
    inventories = {
        reference.casefold(): tuple(numbers)
        for reference, numbers in observed.component_pin_numbers.items()
    }
    pin_functions = {pin.casefold(): value for pin, value in observed.pin_functions.items()}
    pin_types = {pin.casefold(): value for pin, value in observed.pin_electrical_types.items()}

    resolved: dict[str, ComponentRoleBinding] = {}
    issues: list[str] = []
    for binding in sorted(
        role_map.entries, key=lambda item: (item.part_id.casefold(), item.part_id)
    ):
        references = tuple(
            sorted(
                references_by_part_id.get(binding.part_id, ()),
                key=lambda item: (item.casefold(), item),
            )
        )
        if not references:
            issues.append(
                f"Component role map for PART_ID {binding.part_id!r} is stale: "
                "no native component uses this exact PART_ID."
            )
            continue

        expected_pins = tuple(
            sorted(binding.pins, key=lambda item: (item.number.casefold(), item.number))
        )
        for reference in references:
            key = reference.casefold()
            component = components[key]
            actual_symbol = symbols.get(key)
            if actual_symbol != binding.symbol:
                issues.append(
                    f"Component role map for PART_ID {binding.part_id!r} is stale at {reference}: "
                    f"native symbol is {actual_symbol or '<missing>'!r}, "
                    f"expected {binding.symbol!r}."
                )
                continue
            if component.footprint != binding.footprint:
                issues.append(
                    f"Component role map for PART_ID {binding.part_id!r} is stale at {reference}: "
                    f"native footprint is {component.footprint or '<missing>'!r}, "
                    f"expected {binding.footprint!r}."
                )
                continue

            actual_numbers = inventories.get(key, ())
            actual_pins = tuple(
                (
                    number,
                    pin_functions.get(f"{reference}.{number}".casefold()),
                    pin_types.get(f"{reference}.{number}".casefold()),
                )
                for number in actual_numbers
            )
            expected_signature = tuple(
                (item.number, item.function, item.electrical_type.casefold())
                for item in expected_pins
            )
            actual_signature = tuple(
                (number, function, electrical_type.casefold() if electrical_type else None)
                for number, function, electrical_type in sorted(
                    actual_pins, key=lambda item: (item[0].casefold(), item[0])
                )
            )
            if actual_signature != expected_signature:
                issues.append(
                    f"Component role map for PART_ID {binding.part_id!r} is stale at {reference}: "
                    "the complete native pin number, function, and electrical-type inventory "
                    "does not match."
                )
                continue
            resolved[key] = binding
    return ComponentRoleResolution(
        by_reference=resolved,
        issues=tuple(issues),
        role_map_sha256=component_role_map_sha256(role_map),
        netlist_sha256=netlist_sha256,
        observed=observed,
    )
