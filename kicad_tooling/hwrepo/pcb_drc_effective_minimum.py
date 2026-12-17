"""Resolve explicitly configured PCB DRC floors against audited version defaults."""

from collections.abc import Mapping


def effective_drc_minimum_nm(
    configured_nm: int | None, kicad_version: str, defaults_nm: Mapping[str, int]
) -> int:
    """Resolve a setting only for a version with a reviewed default."""
    default_nm = defaults_nm[kicad_version]
    return default_nm if configured_nm is None else configured_nm
