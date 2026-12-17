"""Exact nominal thermal-via drill aspect-ratio comparison."""

from .model_primitives import PositiveCount, StrictModel


class ThermalViaAspectLimit(StrictModel):
    """Project-reviewed nominal plated drill depth and maximum ratio."""

    drill_depth_um: PositiveCount
    maximum_ratio_milli: PositiveCount


def thermal_via_aspect_satisfied(drill_nm: int | None, depth_um: int, maximum_milli: int) -> bool:
    """Compare depth / drill diameter to an inclusive ratio in thousandths."""
    return (
        drill_nm is not None and drill_nm > 0 and depth_um * 1_000_000 <= drill_nm * maximum_milli
    )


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
