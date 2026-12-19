"""Find explicitly named supply pins omitted from a configured IC decoupling map."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_identity import power_function_key
from .ic_decoupling_models import IcDecouplingMap
from .netlist_contract_models import NetlistContract
from .pin_complete_inventory import incomplete_symbol_references


@dataclass(frozen=True, slots=True)
class UnmappedIcSupplyPin:
    """One native supply pin on a mapped IC that needs a project decision."""

    reference: str
    pin: str
    function: str
    reason: str = "No matching requirement or exclusion"
    is_device: bool = False


def _named_supply(function: str | None) -> bool:
    if function is None:
        return False
    return (
        power_function_key(function) is not None
        or power_function_key(re.sub(r"[0-9]+$", "", function)) is not None
    )


def unmapped_ic_decoupling_pins(
    observed: NetlistContract, mapping: IcDecouplingMap | None
) -> tuple[UnmappedIcSupplyPin, ...]:
    """Inspect mapped fitted ICs for named native power inputs without a decision.

    A recognized name is a review clue. It does not establish a decoupling need.
    """
    if mapping is None:
        return ()
    mapped = {item.power_pin.casefold() for item in mapping.requirements}
    exclusions = {item.pin.casefold(): item.expected_function for item in mapping.excluded_pins}
    references = {item.ic_reference for item in mapping.requirements}
    identities_match: dict[str, bool] = {}
    for requirement in mapping.requirements:
        reference = requirement.ic_reference
        component = lookup_unique_casefold(observed.components, reference)
        symbol = lookup_unique_casefold(observed.component_symbols, reference)
        matches = (
            component is not None
            and symbol == requirement.expected_ic_symbol
            and component.value == requirement.expected_ic_value
            and component.footprint == requirement.expected_ic_footprint
            and (
                requirement.expected_ic_part_id is None
                or component.part_id == requirement.expected_ic_part_id
            )
        )
        key = reference.casefold()
        identities_match[key] = identities_match.get(key, True) and matches
    mapped_pin_by_reference: dict[str, str] = {}
    for item in sorted(mapping.requirements, key=lambda item: item.power_pin.casefold()):
        mapped_pin_by_reference.setdefault(item.ic_reference.casefold(), item.power_pin)
    missing_inventory: set[str] = set()
    incomplete = {
        ref.casefold() for ref in incomplete_symbol_references(observed, tuple(references))
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}
    found: list[UnmappedIcSupplyPin] = []
    for reference in sorted(references, key=str.casefold):
        if reference.casefold() in dnp:
            continue
        inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
        if reference.casefold() in incomplete or not inventory:
            missing_inventory.add(reference.casefold())
            found.append(
                UnmappedIcSupplyPin(
                    reference,
                    mapped_pin_by_reference[reference.casefold()],
                    "unknown",
                    "Native IC pin inventory is missing or ambiguous",
                )
            )
            continue
        inventory_numbers = {number.casefold() for number in inventory}
        for item in mapping.requirements:
            if (
                item.ic_reference.casefold() == reference.casefold()
                and item.power_pin.rpartition(".")[2].casefold() not in inventory_numbers
            ):
                found.append(
                    UnmappedIcSupplyPin(
                        reference,
                        item.power_pin,
                        "missing",
                        "Mapped supply pin is absent from native inventory",
                    )
                )
        for number in sorted(inventory, key=str.casefold):
            pin = f"{reference}.{number}"
            if pin.casefold() in mapped:
                continue
            kind = lookup_unique_casefold(observed.pin_electrical_types, pin)
            function = lookup_unique_casefold(observed.pin_functions, pin)
            if kind is None:
                if function is None or not function.strip() or function == "~":
                    found.append(
                        UnmappedIcSupplyPin(
                            reference,
                            pin,
                            "unknown",
                            "Native pin lacks usable role and electrical-type evidence",
                        )
                    )
                elif _named_supply(function):
                    found.append(
                        UnmappedIcSupplyPin(
                            reference,
                            pin,
                            function,
                            "Supply function lacks native electrical-type evidence",
                        )
                    )
                continue
            if kind.casefold() != "power_in":
                if function is not None and _named_supply(function):
                    found.append(
                        UnmappedIcSupplyPin(
                            reference,
                            pin,
                            function,
                            "Supply function conflicts with native electrical type",
                        )
                    )
                continue
            if function is None or not function.strip() or function == "~":
                found.append(
                    UnmappedIcSupplyPin(
                        reference, pin, "unknown", "Native power input lacks a usable function name"
                    )
                )
                continue
            if (
                exclusions.get(pin.casefold()) == function
                and identities_match[reference.casefold()]
            ):
                continue
            if pin.casefold() in exclusions and not identities_match[reference.casefold()]:
                found.append(
                    UnmappedIcSupplyPin(
                        reference,
                        pin,
                        function,
                        "Reviewed exclusion belongs to a changed IC identity",
                    )
                )
                continue
            # Numbered supply functions such as VDD1 retain their base role.
            if not _named_supply(function):
                continue
            found.append(UnmappedIcSupplyPin(reference, pin, function))
    if mapping.review_all_ics:
        mapped_ics = {reference.casefold() for reference in references}
        excluded_ics = {item.reference.casefold(): item for item in mapping.excluded_ics}
        dnp = {reference.casefold() for reference in observed.dnp_components}
        for reference in sorted(observed.components, key=str.casefold):
            key = reference.casefold()
            if not re.fullmatch(r"(?:U|IC)[0-9]+", reference, re.IGNORECASE):
                continue
            if key in mapped_ics or key in dnp:
                continue
            component = lookup_unique_casefold(observed.components, reference)
            symbol = lookup_unique_casefold(observed.component_symbols, reference)
            exclusion = excluded_ics.get(key)
            if exclusion is not None:
                if (
                    component is not None
                    and symbol == exclusion.expected_symbol
                    and component.footprint == exclusion.expected_footprint
                    and (
                        exclusion.expected_value is None
                        or component.value == exclusion.expected_value
                    )
                    and (
                        exclusion.expected_part_id is None
                        or component.part_id == exclusion.expected_part_id
                    )
                ):
                    continue
                reason = "Reviewed IC exclusion no longer matches native identity"
            else:
                reason = "IC is absent from the configured decoupling map"
            found.append(
                UnmappedIcSupplyPin(reference, reference, symbol or "unknown", reason, True)
            )
        for key, exclusion in excluded_ics.items():
            if key not in {reference.casefold() for reference in observed.components}:
                found.append(
                    UnmappedIcSupplyPin(
                        exclusion.reference,
                        exclusion.reference,
                        "missing",
                        "Reviewed IC exclusion has no native component",
                        True,
                    )
                )
    for exclusion in mapping.excluded_pins:
        pin = exclusion.pin
        reference, _, number = pin.rpartition(".")
        if reference.casefold() in dnp or reference.casefold() in missing_inventory:
            continue
        inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
        function = lookup_unique_casefold(observed.pin_functions, pin)
        kind = lookup_unique_casefold(observed.pin_electrical_types, pin)
        present = inventory is not None and number.casefold() in {n.casefold() for n in inventory}
        if (
            not present
            or function != exclusion.expected_function
            or kind is None
            or kind.casefold() != "power_in"
        ):
            found = [item for item in found if item.pin.casefold() != pin.casefold()]
            found.append(
                UnmappedIcSupplyPin(
                    reference,
                    pin,
                    function or "missing",
                    "Reviewed exclusion no longer matches the native pin inventory or function",
                )
            )
    return tuple(sorted(found, key=lambda item: item.pin.casefold()))
