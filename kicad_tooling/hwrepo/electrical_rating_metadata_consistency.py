"""Reconcile reviewed terminal metadata across electrical contract families."""

from .component_rating_models import ComponentPowerRatingAnalysis, ComponentVoltageRatingAnalysis
from .connector_contact_rating_models import ConnectorContactRatingAnalysis
from .connector_coverage_models import ConnectorInterfaceReview
from .mosfet_stress_models import MosfetStressAnalysis
from .pin_connectivity_models import PinConnectivityAnalysis
from .power_connectivity_models import PowerConnectivityAnalysis
from .power_path_models import PowerPathMap


def validate_rating_metadata_consistency(
    voltage: ComponentVoltageRatingAnalysis | None,
    power: ComponentPowerRatingAnalysis | None,
    relationships: PinConnectivityAnalysis | None,
    mosfet: MosfetStressAnalysis | None = None,
    connectors: ConnectorContactRatingAnalysis | None = None,
    connector_reviews: tuple[ConnectorInterfaceReview, ...] = (),
    power_connectivity: PowerConnectivityAnalysis | None = None,
    power_paths: PowerPathMap | None = None,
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

    if power_paths is not None:
        for path in power_paths.paths:
            for component in (path.start, *path.elements, path.end):
                record(component.reference, component.symbol, symbols, "symbol")
                record(component.reference, component.footprint, footprints, "footprint")
                if component.part_id is not None:
                    record(component.reference, component.part_id, part_ids, "part ID")
            for endpoint in (path.start, path.end):
                if endpoint.pin_function is not None:
                    record(endpoint.pin, endpoint.pin_function, functions, "function")
                if endpoint.pin_electrical_type is not None:
                    record(endpoint.pin, endpoint.pin_electrical_type, types, "electrical type")
            for element in path.elements:
                for pin, function, kind in (
                    (element.side_a_pin, element.side_a_function, element.side_a_electrical_type),
                    (element.side_b_pin, element.side_b_function, element.side_b_electrical_type),
                ):
                    if function is not None:
                        record(pin, function, functions, "function")
                    if kind is not None:
                        record(pin, kind, types, "electrical type")

    if power_connectivity is not None:
        for rail in power_connectivity.rails:
            for endpoint in (
                *(item for group in rail.source_groups for item in group.endpoints),
                *(item for load in rail.loads for item in load.endpoints),
            ):
                record(endpoint.reference, endpoint.symbol, symbols, "symbol")
                record(endpoint.reference, endpoint.footprint, footprints, "footprint")
                for signature in endpoint.pin_signatures:
                    if signature.function is not None:
                        record(signature.pin, signature.function, functions, "function")
                    if signature.electrical_type is not None:
                        record(signature.pin, signature.electrical_type, types, "electrical type")

    for review in connector_reviews:
        for value, index, label in (
            (review.expected_symbol, symbols, "symbol"),
            (review.expected_footprint, footprints, "footprint"),
            (review.expected_part_id, part_ids, "part ID"),
        ):
            if value is not None:
                record(review.reference, value, index, label)
        for number, value in review.expected_pin_functions.items():
            record(f"{review.reference}.{number}", value, functions, "function")
        for number, value in review.expected_pin_electrical_types.items():
            record(f"{review.reference}.{number}", value, types, "electrical type")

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
    if mosfet is not None:
        for device in mosfet.requirements:
            for value, index, label in (
                (device.expected_symbol, symbols, "symbol"),
                (device.expected_footprint, footprints, "footprint"),
                (device.expected_part_id, part_ids, "part ID"),
            ):
                record(device.reference, value, index, label)
            pins = (device.drain_pin, device.gate_pin, device.source_pin)
            for pin, function in zip(
                pins,
                (device.drain_function, device.gate_function, device.source_function),
                strict=True,
            ):
                record(pin, function, functions, "function")
            if device.expected_pin_electrical_types is not None:
                for pin, kind in zip(pins, device.expected_pin_electrical_types, strict=True):
                    record(pin, kind, types, "electrical type")
    if connectors is not None:
        for connector in connectors.requirements:
            for value, index, label in (
                (connector.expected_symbol, symbols, "symbol"),
                (connector.expected_footprint, footprints, "footprint"),
                (connector.expected_part_id, part_ids, "part ID"),
            ):
                record(connector.reference, value, index, label)
            for contact in connector.contacts:
                pin = f"{connector.reference}.{contact.pin_number}"
                record(
                    pin,
                    contact.expected_function,
                    functions,
                    "function",
                )
                if contact.expected_electrical_type is not None:
                    record(pin, contact.expected_electrical_type, types, "electrical type")
                limit = contact.voltage_limit
                if limit is not None and limit.expected_reference_function is not None:
                    record(
                        f"{connector.reference}.{limit.reference_pin_number}",
                        limit.expected_reference_function,
                        functions,
                        "function",
                    )
                if limit is not None and limit.expected_reference_electrical_type is not None:
                    record(
                        f"{connector.reference}.{limit.reference_pin_number}",
                        limit.expected_reference_electrical_type,
                        types,
                        "electrical type",
                    )
