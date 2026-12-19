"""Native reference and pin-number identity boundaries."""


def native_pin_key(pin: str) -> tuple[str, str]:
    """Fold a component reference while preserving its native pin number."""
    reference, separator, number = pin.rpartition(".")
    if not separator or not reference or not number:
        raise ValueError("Native pin requires a reference and pin number")
    return reference.casefold(), number


def is_native_pin_reference(pin: str) -> bool:
    """Return whether a native entry identifies one component pin."""
    reference, separator, number = pin.rpartition(".")
    return bool(reference and separator and number and "." not in reference)
