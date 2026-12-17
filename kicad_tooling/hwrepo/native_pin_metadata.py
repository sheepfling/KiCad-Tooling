"""Resolve native library pin metadata without choosing between conflicting records."""

from xml.etree.ElementTree import Element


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
