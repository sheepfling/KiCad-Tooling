"""Reconcile direct power signatures with reviewed pin relationships."""

from .pin_connectivity_models import PinConnectivityAnalysis
from .power_connectivity_models import PowerConnectivityAnalysis
from .power_signature_inventory import validate_power_signature_inventory


def validate_power_relationship_signatures(power: object, relationships: object) -> None:
    """Reject conflicting native metadata across the two authored contracts."""
    if not isinstance(power, PowerConnectivityAnalysis) or not isinstance(
        relationships, PinConnectivityAnalysis
    ):
        return
    signatures: list[tuple[str, str | None, str | None]] = []
    for rail in power.rails:
        for endpoint in (
            *(item for group in rail.source_groups for item in group.endpoints),
            *(item for load in rail.loads for item in load.endpoints),
        ):
            signatures.extend(
                (item.pin, item.function, item.electrical_type) for item in endpoint.pin_signatures
            )
    for rule in relationships.rules:
        signatures.extend(
            (pin, function, None) for pin, function in rule.expected_pin_functions.items()
        )
        signatures.extend(
            (pin, None, kind) for pin, kind in rule.expected_pin_electrical_types.items()
        )
    validate_power_signature_inventory(signatures)
