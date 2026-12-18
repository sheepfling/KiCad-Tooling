"""Reconcile reviewed terminal metadata across electrical contract families."""

from .component_rating_models import ComponentPowerRatingAnalysis, ComponentVoltageRatingAnalysis
from .pin_connectivity_models import PinConnectivityAnalysis


def validate_rating_metadata_consistency(
    voltage: ComponentVoltageRatingAnalysis | None,
    power: ComponentPowerRatingAnalysis | None,
    relationships: PinConnectivityAnalysis | None,
) -> None:
    """Reject conflicting function or electrical-type expectations for one pin."""
    functions: dict[str, str] = {}
    types: dict[str, str] = {}

    def record(pin: str, value: str, index: dict[str, str], label: str) -> None:
        key, normalized = pin.casefold(), value.casefold() if label == "electrical type" else value
        if key in index and index[key] != normalized:
            raise ValueError(f"Conflicting reviewed {label} for pin {pin!r}")
        index[key] = normalized

    if relationships is not None:
        for rule in relationships.rules:
            for pin, value in rule.expected_pin_functions.items():
                record(pin, value, functions, "function")
            for pin, value in rule.expected_pin_electrical_types.items():
                record(pin, value, types, "electrical type")
    for analysis in (voltage, power):
        if analysis is None:
            continue
        for requirement in analysis.requirements:
            for values, index, label in (
                (requirement.expected_pin_functions, functions, "function"),
                (requirement.expected_pin_electrical_types, types, "electrical type"),
            ):
                if values is not None:
                    for pin, value in zip(requirement.pins, values, strict=True):
                        record(pin, value, index, label)
