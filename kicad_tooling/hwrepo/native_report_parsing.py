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
from .netlist_contract_models import (
    ComponentContract,
    NativeLibraryName,
    NativeLibraryPartIdentity,
    NativeLibraryPartName,
    NativeLibraryPartPinIndex,
    NativeLibraryPinMetadata,
    NativePinNumber,
    NetlistContract,
)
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
        from .contracts import read_regular_bytes

        content, _ = read_regular_bytes(path)
        return native_report_examples_from_bytes(content, kind)
    except (OSError, ValueError, TypeError):
        return ()


def native_report_examples_from_bytes(content: bytes, kind: str) -> tuple[str, ...]:
    """Read a few rule descriptions from already captured KiCad report bytes."""
    try:
        data = _mapping(json.loads(content.decode("utf-8")), "KiCad report")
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
    return read_netlist_bytes(path.read_bytes())


def read_netlist_bytes(content: bytes) -> NetlistContract:
    """Parse a previously captured netlist without reopening its source path."""
    tree = ET.fromstring(content)
    library_parts: dict[NativeLibraryPartIdentity, NativeLibraryPartPinIndex] = {}
    for part in tree.findall("./libparts/libpart"):
        library_name = part.get("lib", "")
        part_name = part.get("part", "")
        if not library_name.strip() or not part_name.strip():
            continue
        identity = NativeLibraryPartIdentity(
            library_name=NativeLibraryName(library_name),
            part_name=NativeLibraryPartName(part_name),
        )
        pin_metadata_by_number: dict[NativePinNumber, NativeLibraryPinMetadata] = {}
        for pin in part.findall("./pins/pin"):
            number = pin.get("num", "").strip()
            if not number:
                continue
            pin_number = NativePinNumber(number)
            previous = pin_metadata_by_number.get(pin_number)
            function = pin.get("name", "").strip()
            electrical_type = pin.get("type", "").strip()
            pin_metadata_by_number[pin_number] = NativeLibraryPinMetadata(
                function=(
                    function
                    if function and function != "~"
                    else previous.function
                    if previous is not None
                    else None
                ),
                electrical_type=(
                    electrical_type.casefold()
                    if electrical_type
                    else previous.electrical_type
                    if previous is not None
                    else None
                ),
            )
        library_parts[identity] = NativeLibraryPartPinIndex(pins_by_number=pin_metadata_by_number)
    components: dict[str, ComponentContract] = {}
    dnp_components: list[str] = []
    component_symbols: dict[str, str] = {}
    pin_functions: dict[str, str] = {}
    pin_electrical_types: dict[str, str] = {}
    component_pin_numbers: dict[str, tuple[str, ...]] = {}
    for comp in tree.findall("./components/comp"):
        ref = comp.attrib["ref"]
        if ref in components:
            raise ValueError("Duplicate reference in netlist")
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
            library_name = source.get("lib", "")
            part_name = source.get("part", "")
            if not library_name.strip() or not part_name.strip():
                continue
            identity = NativeLibraryPartIdentity(
                library_name=NativeLibraryName(library_name),
                part_name=NativeLibraryPartName(part_name),
            )
            component_symbols[ref] = f"{identity.library_name}:{identity.part_name}"
            library_part = library_parts.get(identity)
            numbers: set[str] = set()
            if library_part is not None:
                numbers.update(str(number) for number in library_part.pin_numbers)
            numbers.update(
                number
                for pin in comp.findall("./units/unit/pins/pin")
                if (number := pin.get("num", "").strip())
            )
            component_pin_numbers[ref] = tuple(sorted(numbers))
            for number in sorted(numbers):
                pin_metadata = (
                    library_part.pins_by_number.get(NativePinNumber(number))
                    if library_part is not None
                    else None
                )
                if pin_metadata is not None:
                    if pin_metadata.function:
                        pin_functions[f"{ref}.{number}"] = pin_metadata.function
                    if pin_metadata.electrical_type:
                        pin_electrical_types[f"{ref}.{number}"] = pin_metadata.electrical_type
    nets: dict[str, tuple[str, ...]] = {}
    for net in tree.findall("./nets/net"):
        name = net.attrib["name"].lstrip("/")
        if name in nets:
            raise ValueError("Duplicate normalized net name")
        pins: list[str] = []
        for node in net.findall("node"):
            pin_number = node.attrib["pin"].strip()
            pin = f"{node.attrib['ref']}.{pin_number}"
            pins.append(pin)
            if pin not in pin_functions and (function := node.get("pinfunction", "")):
                normalized = function.removesuffix(f"_{node.attrib['pin']}").strip()
                if normalized and normalized != "~":
                    pin_functions[pin] = normalized
            reference, number = pin.rsplit(".", 1)
            if reference in components:
                component_pin_numbers[reference] = tuple(
                    sorted(set(component_pin_numbers.get(reference, ())) | {number})
                )
        nets[name] = tuple(sorted(pins))
    return NetlistContract(
        components=components,
        nets=nets,
        dnp_components=tuple(sorted(dnp_components)),
        component_symbols=component_symbols,
        pin_functions=pin_functions,
        pin_electrical_types=pin_electrical_types,
        component_pin_numbers=component_pin_numbers,
    )


def check_netlist(
    path: Path, validation: PcbValidationContract | SchematicValidationContract
) -> NetlistContract:
    """Compare a native export with reviewed expectations, never an empty scaffold."""
    contract = read_netlist(path)
    return check_netlist_contract(contract, validation)


def check_netlist_contract(
    contract: NetlistContract,
    validation: PcbValidationContract | SchematicValidationContract,
) -> NetlistContract:
    """Compare one already parsed netlist observation with reviewed expectations."""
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
