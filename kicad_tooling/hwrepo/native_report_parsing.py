"""Parse native KiCad reports and netlists into typed evidence."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from pathlib import Path
from typing import Literal, cast

from pydantic import JsonValue

from .connector_identity import similar_connector_pin_groups
from .kicad_compatibility import require_cli_profile
from .native_net_identity import validate_native_net_codes
from .native_pin_metadata import (
    native_library_pin_inventory,
    native_library_pin_metadata,
    native_no_connect_pins,
    native_node_pin_functions,
    native_node_pin_types,
)
from .netlist_contract_models import ComponentContract, NetlistContract
from .netlist_pins import is_native_unconnected_net_name
from .project_models import (
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
    SchematicValidationContract,
)
from .return_nets import return_net_groups


def _mapping(value: JsonValue, label: str) -> Mapping[str, JsonValue]:
    if not isinstance(value, dict):
        raise TypeError(f"{label}: expected object")
    return cast(Mapping[str, JsonValue], value)


def _sequence(value: JsonValue, label: str) -> tuple[JsonValue, ...]:
    if not isinstance(value, list):
        raise TypeError(f"{label}: expected list")
    return tuple(cast(list[JsonValue], value))


def check_report(
    path: Path,
    kind: Literal["erc", "drc"],
    config: ProjectConfig | None = None,
) -> int:
    """Adapter: parse a third-party KiCad report to one typed count."""
    decoded: JsonValue = json.loads(path.read_text(encoding="utf-8"))
    data = _mapping(decoded, "KiCad report")
    version = data.get("kicad_version")
    if not isinstance(version, str) or not version:
        raise ValueError("Missing KiCad report identity")
    if config is not None:
        require_cli_profile(config)
        if version != config.kicad_version:
            raise ValueError("Report toolchain identity differs")
        if data.get("$schema") != f"https://schemas.kicad.org/{kind}.v1.json":
            raise ValueError("Unexpected report schema")
        if data.get("included_severities") != ["error", "warning", "exclusion"]:
            raise ValueError("Report must include errors, warnings and exclusions")
        ignored = _sequence(data.get("ignored_checks"), "ignored-check inventory")
        keys = tuple(str(_mapping(item, "ignored check").get("key", "")) for item in ignored)
        expected = (
            config.validation.expected_ignored_checks.erc
            if kind == "erc"
            else config.validation.expected_ignored_checks.drc
        )
        if sorted(keys) != sorted(expected):
            raise ValueError(f"Disabled-check inventory changed: {keys}")
    if kind == "erc":
        sheets = _sequence(data.get("sheets"), "ERC sheets")
        if not sheets:
            raise ValueError("Missing ERC sheets")
        findings = tuple(
            _sequence(_mapping(sheet, "ERC sheet").get("violations"), "ERC findings")
            for sheet in sheets
        )
    else:
        drc_categories = ("violations", "unconnected_items")
        if config is None or config.kind is not ProjectKind.PCB_ONLY:
            drc_categories += ("schematic_parity",)
        findings = tuple(_sequence(data.get(key), f"DRC {key}") for key in drc_categories)
    return sum(len(items) for items in findings)


def native_report_examples(path: Path, kind: str) -> tuple[str, ...]:
    """Read a few rule descriptions from KiCad JSON for the repair coach."""
    try:
        data = _mapping(json.loads(path.read_text(encoding="utf-8")), "KiCad report")
        if kind == "erc":
            sheets = _sequence(data.get("sheets"), "ERC sheets")
            groups = tuple(
                _sequence(_mapping(sheet, "ERC sheet").get("violations"), "ERC findings")
                for sheet in sheets
            )
        else:
            groups = tuple(
                _sequence(data.get(key), f"DRC {key}")
                for key in ("violations", "unconnected_items", "schematic_parity")
                if data.get(key) is not None
            )
        examples: list[str] = []
        for group in groups:
            for item in group:
                record = _mapping(item, "KiCad finding")
                rule, description = record.get("type"), record.get("description")
                if isinstance(rule, str) and isinstance(description, str):
                    examples.append(f"{rule}: {description}")
                if len(examples) == 3:
                    return tuple(examples)
        return tuple(examples)
    except (OSError, ValueError, TypeError):
        return ()


def read_netlist(path: Path) -> NetlistContract:
    """Parse actual KiCad names, including hierarchical nets and unassigned footprints."""
    tree = ET.parse(path).getroot()
    library_pins: dict[tuple[str, str], dict[str, str]] = {}
    library_pin_types: dict[tuple[str, str], dict[str, str]] = {}
    conflicting_types: dict[str, frozenset[str]] = {}
    library_pin_numbers: dict[tuple[str, str], tuple[str, ...]] = {}
    complete_library_parts: set[tuple[str, str]] = set()
    conflicting_functions: dict[str, frozenset[str]] = {}
    for part in tree.findall("./libparts/libpart"):
        identity = (part.get("lib", ""), part.get("part", ""))
        if all(identity):
            if identity in library_pin_numbers:
                raise ValueError(f"Duplicate native library part: {':'.join(identity)}")
            library_elements = part.findall("./pins/pin")
            library_pins[identity], ambiguous_functions = native_library_pin_metadata(
                library_elements, "name"
            )
            conflicting_functions[":".join(identity)] = ambiguous_functions
            library_pin_numbers[identity], complete = native_library_pin_inventory(library_elements)
            if complete:
                complete_library_parts.add(identity)
            library_pin_types[identity], ambiguous_types = native_library_pin_metadata(
                library_elements, "type", casefold=True
            )
            conflicting_types[":".join(identity)] = ambiguous_types
    components: dict[str, ComponentContract] = {}
    dnp_components: list[str] = []
    component_symbols: dict[str, str] = {}
    pin_functions: dict[str, str] = {}
    pin_electrical_types: dict[str, str] = {}
    component_pin_numbers: dict[str, tuple[str, ...]] = {}
    complete_symbol_inventories: list[str] = []
    component_references: set[str] = set()
    for comp in tree.findall("./components/comp"):
        ref = comp.attrib["ref"]
        if ref.casefold() in component_references:
            raise ValueError("Duplicate reference in netlist")
        component_references.add(ref.casefold())
        dnp_properties = comp.findall("./property[@name='dnp']")
        if len(dnp_properties) > 1:
            raise ValueError(f"Repeated native dnp property at {ref}")
        if dnp_properties:
            property_ = dnp_properties[0]
            if len(property_):
                raise ValueError(f"Nested native dnp property at {ref}")
            dnp_value = property_.get("value", property_.text or "").strip().casefold()
            if dnp_value not in {"", "true", "yes", "1"}:
                raise ValueError(f"Ambiguous native dnp property at {ref}")
            dnp_components.append(ref)
        components[ref] = ComponentContract(
            value=comp.findtext("value", ""),
            footprint=comp.findtext("footprint", ""),
            part_id=comp.findtext("./fields/field[@name='PART_ID']") or None,
        )
        source = comp.find("libsource")
        if source is not None:
            identity = (source.get("lib", ""), source.get("part", ""))
            if all(identity):
                component_symbols[ref] = ":".join(identity)
                available = library_pins.get(identity, {})
                available_types = library_pin_types.get(identity, {})
                numbers = set(library_pin_numbers.get(identity, ()))
                numbers.update(
                    pin.attrib["num"]
                    for pin in comp.findall("./units/unit/pins/pin")
                    if pin.get("num")
                )
                library_numbers = library_pin_numbers.get(identity, ())
                if identity in complete_library_parts and numbers == set(library_numbers):
                    complete_symbol_inventories.append(ref)
                component_pin_numbers[ref] = tuple(sorted(numbers))
                for number in sorted(numbers):
                    if function := available.get(number):
                        pin_functions[f"{ref}.{number}"] = function
                    if electrical_type := available_types.get(number):
                        pin_electrical_types[f"{ref}.{number}"] = electrical_type
    ambiguous_functions_by_reference = {
        ref: conflicting_functions.get(symbol, frozenset())
        for ref, symbol in component_symbols.items()
    }
    ambiguous_types_by_reference = {
        ref: conflicting_types.get(symbol, frozenset()) for ref, symbol in component_symbols.items()
    }
    nets: dict[str, tuple[str, ...]] = {}
    canonical_references = {reference.casefold(): reference for reference in components}
    declared_pin_numbers = dict(component_pin_numbers)
    assigned_pin_nets: dict[str, str] = {}
    native_nets = tree.findall("./nets/net")
    validate_native_net_codes(native_nets)
    for net in native_nets:
        name = net.attrib["name"].lstrip("/")
        if not name.strip():
            raise ValueError("Native net name is empty")
        if name in nets:
            raise ValueError("Duplicate normalized net name")
        pins: list[str] = []
        for node in net.findall("node"):
            reference = node.attrib["ref"]
            canonical = canonical_references.get(reference.casefold())
            if canonical is None:
                raise ValueError(f"Native node refers to unknown component {reference}")
            if canonical != reference:
                raise ValueError(f"Native node reference {reference} differs from {canonical}")
            number = node.attrib["pin"]
            if not number or number != number.strip():
                raise ValueError(f"Native node at {reference} has an invalid pin number")
            inventory = declared_pin_numbers.get(reference, ())
            if inventory and number not in inventory:
                raise ValueError(
                    f"Native node {reference}.{number} is absent from its symbol pin inventory"
                )
            pin = f"{node.attrib['ref']}.{node.attrib['pin']}"
            previous_net = assigned_pin_nets.get(pin.casefold())
            if previous_net is not None and previous_net != name:
                raise ValueError(f"Native pin {pin} is assigned to both {previous_net} and {name}")
            assigned_pin_nets[pin.casefold()] = name
            pins.append(pin)
            reference, number = pin.rsplit(".", 1)
            if reference in components:
                component_pin_numbers[reference] = tuple(
                    sorted(set(component_pin_numbers.get(reference, ())) | {number})
                )
        # Stacked native nodes may repeat a physical pin on the same net.
        # Retain all XML nodes for metadata conflict detection below.
        nets[name] = tuple(sorted(set(pins)))
    native_nodes = tree.findall("./nets/net/node")
    no_connect = native_no_connect_pins(native_nodes) | frozenset(
        pin for pin, kind in pin_electrical_types.items() if kind == "no_connect"
    )
    for name, assigned_pins in nets.items():
        if not is_native_unconnected_net_name(name) and any(
            pin in no_connect for pin in assigned_pins
        ):
            raise ValueError(f"Native no-connect pin is assigned to electrical net {name}")
    node_functions, conflicting_nodes = native_node_pin_functions(native_nodes)
    for pin in conflicting_nodes:
        pin_functions.pop(pin, None)
    for pin, function in node_functions.items():
        reference, number = pin.rsplit(".", 1)
        if pin in pin_functions and pin_functions[pin] != function:
            pin_functions.pop(pin)
        elif number not in ambiguous_functions_by_reference.get(reference, ()):
            pin_functions.setdefault(pin, function)
    node_types, conflicting_node_types = native_node_pin_types(native_nodes)
    for pin in conflicting_node_types:
        pin_electrical_types.pop(pin, None)
    for pin, kind in node_types.items():
        reference, number = pin.rsplit(".", 1)
        if pin in pin_electrical_types and pin_electrical_types[pin] != kind:
            pin_electrical_types.pop(pin)
        elif number not in ambiguous_types_by_reference.get(reference, frozenset()):
            pin_electrical_types.setdefault(pin, kind)
    return NetlistContract(
        components=components,
        nets=nets,
        dnp_components=tuple(sorted(dnp_components)),
        component_symbols=component_symbols,
        pin_functions=pin_functions,
        pin_electrical_types=pin_electrical_types,
        component_pin_numbers=component_pin_numbers,
        complete_symbol_inventories=tuple(sorted(complete_symbol_inventories)),
    )


def check_netlist(
    path: Path, validation: PcbValidationContract | SchematicValidationContract
) -> NetlistContract:
    """Compare a native export with reviewed expectations, never an empty scaffold."""
    contract = read_netlist(path)
    groups = return_net_groups(contract)
    shown_groups = groups[:5]
    review = (
        " Possible split returns need connector-pinout review: "
        + ", ".join("/".join(group.nets) for group in shown_groups)
        + (f" (+{len(groups) - len(shown_groups)} more)" if len(groups) > len(shown_groups) else "")
        + "."
        if groups
        else ""
    )
    similar = similar_connector_pin_groups(contract)
    if similar:
        shown = similar[:5]
        review += (
            " Similar connector pin functions need review: "
            + ", ".join(f"{group.symbol} {group.function}" for group in shown)
            + (f" (+{len(similar) - len(shown)} more)" if len(similar) > len(shown) else "")
            + "."
        )
    if not validation.components:
        raise ValueError("Complete the component test contract before native validation." + review)
    compared = {
        reference: component
        if validation.components.get(reference) is not None
        and validation.components[reference].part_id is not None
        else component.model_copy(update={"part_id": None})
        for reference, component in contract.components.items()
    }
    if compared != validation.components or contract.nets != validation.nets:
        changed_components = sorted(
            key
            for key in set(contract.components) | set(validation.components)
            if compared.get(key) != validation.components.get(key)
        )
        changed_nets = sorted(
            key
            for key in set(contract.nets) | set(validation.nets)
            if contract.nets.get(key) != validation.nets.get(key)
        )
        raise ValueError(
            f"Independent netlist contract mismatch: components={changed_components}, "
            f"nets={changed_nets}.{review}"
        )
    return contract
