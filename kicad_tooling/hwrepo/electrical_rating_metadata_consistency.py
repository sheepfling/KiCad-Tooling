"""Reconcile reviewed terminal metadata across electrical contract families."""

from .component_rating_models import ComponentPowerRatingAnalysis, ComponentVoltageRatingAnalysis
from .pin_connectivity_models import PinConnectivityAnalysis


def validate_rating_metadata_consistency(
    voltage: ComponentVoltageRatingAnalysis | None,
    power: ComponentPowerRatingAnalysis | None,
    relationships: PinConnectivityAnalysis | None,
) -> None:
    """Reject conflicting terminal and component identity expectations."""
    functions: dict[str, str] = {}
    types: dict[str, str] = {}
    symbols: dict[str, str] = {}
    footprints: dict[str, str] = {}
    part_ids: dict[str, str] = {}

    def record(pin: str, value: str, index: dict[str, str], label: str) -> None:
        key, normalized = pin.casefold(), value.casefold() if label == "electrical type" else value
        if key in index and index[key] != normalized:
            raise ValueError(f"Conflicting reviewed {label} for {pin!r}")
        index[key] = normalized

    if relationships is not None:
        for rule in relationships.rules:
            for pin, value in rule.expected_pin_functions.items():
                record(pin, value, functions, "function")
            for pin, value in rule.expected_pin_electrical_types.items():
                record(pin, value, types, "electrical type")
            for values, index, label in (
                (rule.expected_component_symbols, symbols, "symbol"),
                (rule.expected_component_footprints, footprints, "footprint"),
                (rule.expected_component_part_ids, part_ids, "part ID"),
            ):
                for reference, value in values.items():
                    record(reference, value, index, label)
    for analysis in (voltage, power):
        if analysis is None:
            continue
        for requirement in analysis.requirements:
            for value, index, label in (
                (requirement.expected_symbol, symbols, "symbol"),
                (requirement.expected_footprint, footprints, "footprint"),
                (requirement.expected_part_id, part_ids, "part ID"),
            ):
                record(requirement.reference, value, index, label)
            for values, index, label in (
                (requirement.expected_pin_functions, functions, "function"),
                (requirement.expected_pin_electrical_types, types, "electrical type"),
            ):
                if values is not None:
                    for pin, value in zip(requirement.pins, values, strict=True):
                        record(pin, value, index, label)
