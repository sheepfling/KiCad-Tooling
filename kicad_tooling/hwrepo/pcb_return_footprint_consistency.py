"""Check shared footprint declarations within PCB return contracts."""

from collections.abc import Iterable


def validate_return_footprints(entries: Iterable[tuple[str, str]]) -> None:
    """Require one footprint per component across endpoints and bonds."""
    footprints: dict[str, str] = {}
    for reference, footprint in entries:
        key = reference.casefold()
        if footprints.setdefault(key, footprint) != footprint:
            raise ValueError(f"PCB return requirements conflict on {reference} footprint")
