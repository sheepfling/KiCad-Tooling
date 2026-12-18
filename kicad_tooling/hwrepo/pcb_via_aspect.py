"""Reviewed plated-drill aspect ratio limits and exact comparisons."""

from .model_primitives import PositiveCount, StrictModel


class PcbViaAspectLimit(StrictModel):
    """Reviewed drill depth in micrometers and maximum ratio in thousandths."""

    drill_depth_um: PositiveCount
    maximum_ratio_milli: PositiveCount


def via_aspect_satisfied(drill_nm: int | None, depth_um: int, maximum_milli: int) -> bool:
    """Compare depth / drill without floating-point rounding."""
    return (
        drill_nm is not None and drill_nm > 0 and depth_um * 1_000_000 <= drill_nm * maximum_milli
    )
