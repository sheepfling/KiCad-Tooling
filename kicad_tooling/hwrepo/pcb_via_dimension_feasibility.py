"""Check whether reviewed via dimension bounds admit a nominal geometry."""

from .pcb_via_aspect import PcbViaAspectLimit


def via_dimension_bounds_feasible(
    *,
    minimum_drill_nm: int | None,
    maximum_drill_nm: int | None,
    maximum_diameter_nm: int | None,
    minimum_annular_nm: int | None,
    radial_loss_nm: int = 0,
    aspect: PcbViaAspectLimit | None = None,
) -> bool:
    """Check inclusive bounds using the smallest feasible integer-nm drill."""
    drill = max(1, minimum_drill_nm or 0)
    if aspect is not None:
        numerator = aspect.drill_depth_um * 1_000_000
        drill = max(
            drill, (numerator + aspect.maximum_ratio_milli - 1) // aspect.maximum_ratio_milli
        )
    if maximum_drill_nm is not None and drill > maximum_drill_nm:
        return False
    if maximum_diameter_nm is not None:
        required_diameter = drill + max(1, 2 * ((minimum_annular_nm or 0) + radial_loss_nm))
        if required_diameter > maximum_diameter_nm:
            return False
    return True
