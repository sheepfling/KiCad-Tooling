"""Check shared identities and pin assignments across authored power paths."""

from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .power_path_models import PowerPathRequirement


def validate_power_path_inventory(paths: Iterable["PowerPathRequirement"]) -> None:
    """Reject incompatible declarations for the same physical component or pin."""
    identities: dict[str, dict[str, str]] = {}
    assignments: dict[str, tuple[str, str]] = {}
    for path in paths:
        for endpoint in (path.start, path.end):
            fields = {
                "symbol": endpoint.symbol,
                "footprint": endpoint.footprint,
                "part_id": endpoint.part_id,
                "value": endpoint.value,
            }
            _identity(identities, endpoint.reference, fields, path.id)
            _assignment(assignments, endpoint.pin, endpoint.net, path.id)
        for element in path.elements:
            fields = {
                "symbol": element.symbol,
                "footprint": element.footprint,
                "part_id": element.part_id,
                "value": element.value,
            }
            _identity(identities, element.reference, fields, path.id)
            _assignment(assignments, element.side_a_pin, element.side_a_net, path.id)
            _assignment(assignments, element.side_b_pin, element.side_b_net, path.id)


def _identity(
    identities: dict[str, dict[str, str]],
    reference: str,
    fields: dict[str, str | None],
    path: str,
) -> None:
    current = identities.setdefault(reference.casefold(), {})
    for field, value in fields.items():
        if value is None:
            continue
        if field in current and current[field] != value:
            raise ValueError(f"Power path {path!r} conflicts on {reference} {field}")
        current[field] = value


def _assignment(assignments: dict[str, tuple[str, str]], pin: str, net: str, path: str) -> None:
    previous = assignments.get(pin.casefold())
    if previous is not None and previous[0] != net:
        raise ValueError(f"Power paths {previous[1]!r} and {path!r} assign {pin} to different nets")
    assignments[pin.casefold()] = (net, path)
