"""Collect reviewed signatures from mapped series power paths."""

from .power_path_models import PowerPathMap


def power_path_signatures(mapping: PowerPathMap) -> tuple[tuple[str, str | None, str | None], ...]:
    """Return authored native pin metadata for every mapped path contact."""
    signatures: list[tuple[str, str | None, str | None]] = []
    for path in mapping.paths:
        for endpoint in (path.start, path.end):
            signatures.append((endpoint.pin, endpoint.pin_function, endpoint.pin_electrical_type))
        for element in path.elements:
            signatures.extend(
                (
                    (element.side_a_pin, element.side_a_function, element.side_a_electrical_type),
                    (element.side_b_pin, element.side_b_function, element.side_b_electrical_type),
                )
            )
    return tuple(signatures)
