"""Reconcile authored native power-pin signatures across requirements."""

from collections.abc import Iterable

from .native_pin_identity import native_pin_key


def validate_power_signature_inventory(
    signatures: Iterable[tuple[str, str | None, str | None]],
) -> None:
    """Reject contradictory functions or electrical types for the same pin."""
    inventory: dict[tuple[str, str], dict[str, str]] = {}
    for pin, function, electrical_type in signatures:
        fields = inventory.setdefault(native_pin_key(pin), {})
        for label, value in (("function", function), ("electrical type", electrical_type)):
            if value is None:
                continue
            normalized = value.casefold() if label == "electrical type" else value
            if fields.setdefault(label, normalized) != normalized:
                raise ValueError(f"Power requirements conflict on {pin} {label}")
