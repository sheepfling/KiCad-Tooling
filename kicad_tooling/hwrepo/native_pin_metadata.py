"""Resolve native library pin metadata without choosing between conflicting records."""

from xml.etree.ElementTree import Element


def native_library_pin_inventory(pins: list[Element]) -> tuple[tuple[str, ...], bool]:
    """Retain stacked numbers while withholding completeness for malformed inventory."""
    numbers = {pin.get("num", "") for pin in pins}
    valid = {number for number in numbers if number and number == number.strip()}
    complete = bool(valid) and valid == numbers and len({n.casefold() for n in valid}) == len(valid)
    return tuple(sorted(valid)), complete


def native_library_pin_metadata(
    pins: list[Element], attribute: str, *, casefold: bool = False
) -> tuple[dict[str, str], frozenset[str]]:
    """Return unique metadata and pin numbers with conflicting nonempty values."""
    values: dict[str, set[str]] = {}
    for pin in pins:
        number = pin.get("num", "")
        value = pin.get(attribute, "").strip()
        if not number or not value or value == "~":
            continue
        values.setdefault(number, set()).add(value.casefold() if casefold else value)
    return (
        {number: next(iter(items)) for number, items in values.items() if len(items) == 1},
        frozenset(number for number, items in values.items() if len(items) > 1),
    )


def native_node_pin_functions(nodes: list[Element]) -> tuple[dict[str, str], frozenset[str]]:
    """Resolve fallback node functions only when all occurrences agree."""
    values: dict[str, set[str]] = {}
    for node in nodes:
        number = node.get("pin", "")
        reference = node.get("ref", "")
        function = node.get("pinfunction", "").removesuffix(f"_{number}").strip()
        if number and reference and function and function != "~":
            values.setdefault(f"{reference}.{number}", set()).add(function)
    return (
        {pin: next(iter(items)) for pin, items in values.items() if len(items) == 1},
        frozenset(pin for pin, items in values.items() if len(items) > 1),
    )


def native_node_pin_types(nodes: list[Element]) -> tuple[dict[str, str], frozenset[str]]:
    """Resolve base electrical types, preserving conflicts across native nodes."""
    values: dict[str, set[str]] = {}
    for node in nodes:
        reference, number = node.get("ref", ""), node.get("pin", "")
        kind = node.get("pintype", "").strip().casefold().removesuffix("+no_connect")
        if reference and number and kind:
            values.setdefault(f"{reference}.{number}", set()).add(kind)
    return (
        {pin: next(iter(items)) for pin, items in values.items() if len(items) == 1},
        frozenset(pin for pin, items in values.items() if len(items) > 1),
    )


def native_no_connect_pins(nodes: list[Element]) -> frozenset[str]:
    """Return pins explicitly marked no-connect in native node metadata."""
    return frozenset(
        f"{node.get('ref')}.{node.get('pin')}"
        for node in nodes
        if node.get("ref")
        and node.get("pin")
        and (
            node.get("pintype", "").strip().casefold() == "no_connect"
            or node.get("pintype", "").strip().casefold().endswith("+no_connect")
        )
    )
