"""Exact nominal thermal-via drill aspect-ratio comparison."""

from .pcb_via_aspect import PcbViaAspectLimit, via_aspect_satisfied


class ThermalViaAspectLimit(PcbViaAspectLimit):
    """Project-reviewed nominal plated drill depth and maximum ratio."""


def thermal_via_aspect_satisfied(drill_nm: int | None, depth_um: int, maximum_milli: int) -> bool:
    """Compare depth / drill diameter to an inclusive ratio in thousandths."""
    return via_aspect_satisfied(drill_nm, depth_um, maximum_milli)


def require_counted_via_aspect(
    counted: bool, drill_nm: int | None, limit: ThermalViaAspectLimit | None
) -> None:
    """Validate the retained counted-via aspect evidence."""
    if (
        counted
        and limit is not None
        and not thermal_via_aspect_satisfied(
            drill_nm, limit.drill_depth_um, limit.maximum_ratio_milli
        )
    ):
        raise ValueError("Counted thermal vias must meet the authored aspect ratio")
