"""Reconcile native pin signatures across connector and power path maps."""

from .connector_coverage_models import ConnectorInterfaceReview
from .power_path_models import PowerPathMap
from .power_path_signatures import power_path_signatures
from .power_signature_inventory import validate_power_signature_inventory


def validate_power_path_connector_signatures(
    mapping: PowerPathMap, reviews: tuple[ConnectorInterfaceReview, ...]
) -> None:
    """Require agreement on shared native pin metadata."""
    signatures = list(power_path_signatures(mapping))
    for review in reviews:
        signatures.extend(
            (f"{review.reference}.{number}", function, None)
            for number, function in review.expected_pin_functions.items()
        )
        signatures.extend(
            (f"{review.reference}.{number}", None, kind)
            for number, kind in review.expected_pin_electrical_types.items()
        )
    validate_power_signature_inventory(signatures)
