"""Validate and compare explicitly reviewed connector pin metadata."""

from collections.abc import Mapping

from .netlist_contract_models import NetlistContract
from .pin_relationship_functions import pin_electrical_type_issues, pin_function_issues


def validate_reviewed_pin_metadata(
    pin_map: Mapping[str, str],
    functions: Mapping[str, str],
    electrical_types: Mapping[str, str],
) -> None:
    """Require exact mapped component pin numbers for metadata expectations."""
    mapped = set(pin_map.values())
    if not set(functions) <= mapped or not set(electrical_types) <= mapped:
        raise ValueError("Reviewed pin metadata must name mapped component pins")


def reviewed_pin_metadata_issues(
    observed: NetlistContract,
    reference: str,
    functions: Mapping[str, str],
    electrical_types: Mapping[str, str],
) -> tuple[str, ...]:
    """Compare requested metadata through the shared native pin checks."""
    return (
        *pin_function_issues(observed, {f"{reference}.{n}": v for n, v in functions.items()}),
        *pin_electrical_type_issues(
            observed, {f"{reference}.{n}": v for n, v in electrical_types.items()}
        ),
    )
