"""Name the exact bounded Gerber geometry profile in a copper review."""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from .release_fabrication_copper_models import CopperGeometryScope
from .release_fabrication_copper_regions import CopperRegion


def fabrication_copper_scope(regions: Sequence[CopperRegion]) -> CopperGeometryScope:
    """Return the stable scope name for the pad and conductor-region profile."""
    has_rectangular = any(
        region.is_pad_flash and region.pad_flash_shape == "rectangle" for region in regions
    )
    has_obround = any(
        region.is_pad_flash and region.pad_flash_shape == "obround" for region in regions
    )
    has_roundrect = any(
        region.is_pad_flash and region.pad_flash_shape == "roundrect" for region in regions
    )
    has_bounded_regions = any(not region.is_pad_flash for region in regions)
    if has_roundrect:
        shapes = tuple(
            shape
            for enabled, shape in (
                (has_rectangular, "rectangular"),
                (has_obround, "obround"),
                (True, "roundrect"),
            )
            if enabled
        )
        profile = f"positive_x2_circular_primitives_and_{'_and_'.join(shapes)}_pad_flashes"
        scope = f"{profile}_and_bounded_regions" if has_bounded_regions else profile
        return cast(CopperGeometryScope, scope)
    if has_obround:
        if has_rectangular and has_bounded_regions:
            return (
                "positive_x2_circular_primitives_and_rectangular_and_obround_pad_flashes_"
                "and_bounded_regions"
            )
        if has_rectangular:
            return "positive_x2_circular_primitives_and_rectangular_and_obround_pad_flashes"
        if has_bounded_regions:
            return "positive_x2_circular_primitives_and_obround_pad_flashes_and_bounded_regions"
        return "positive_x2_circular_primitives_and_obround_pad_flashes"
    if has_rectangular:
        return (
            "positive_x2_circular_primitives_and_rectangular_pad_flashes_and_bounded_regions"
            if has_bounded_regions
            else "positive_x2_circular_primitives_and_rectangular_pad_flashes"
        )
    if any(region.boundary_error2 for region in regions):
        return "positive_x2_circular_primitives_and_bounded_arc_regions"
    return "positive_x2_circular_primitives_and_single_contour_linear_regions"
