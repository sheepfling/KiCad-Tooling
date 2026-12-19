"""Check consistency of authored island mode and area requirements."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_island_area_models import (
    PcbZoneIslandAreaMap,
    PcbZoneIslandAreaRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_island_removal_models import (
    PcbZoneIslandRemovalMap,
)
from kicad_tooling.hwrepo.pcb_zone_pad_connection_models import PcbZonePadConnectionMap
from kicad_tooling.hwrepo.pcb_zone_thermal_gap_models import PcbZoneThermalGapMap
from kicad_tooling.hwrepo.pcb_zone_thermal_width_models import PcbZoneThermalWidthMap

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]
ZONE = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"


def test_area_threshold_requires_compatible_authored_mode() -> None:
    area = PcbZoneIslandAreaMap(
        requirements=(
            PcbZoneIslandAreaRequirement(
                zone_uuid=ZONE, minimum_area_nm2=1_000_000, basis="Synthetic"
            ),
        )
    )
    assert DesignLintPolicy(pcb_zone_island_area_map=area)
    for mode in ("always", "never", "area"):
        modes = PcbZoneIslandRemovalMap.model_validate(
            {"requirements": ({"zone_uuid": ZONE.upper(), "mode": mode, "basis": "Synthetic"},)}
        )
        if mode == "area":
            assert DesignLintPolicy(
                pcb_zone_island_area_map=area, pcb_zone_island_removal_map=modes
            )
        else:
            with pytest.raises(ValidationError, match="requires area-mode"):
                DesignLintPolicy(pcb_zone_island_area_map=area, pcb_zone_island_removal_map=modes)


@pytest.mark.parametrize("mode", ["thermal", "tht_thermal", "solid", "none"])
def test_thermal_geometry_requires_compatible_connection_mode(mode: str) -> None:
    connections = PcbZonePadConnectionMap.model_validate(
        {"requirements": ({"zone_uuid": ZONE, "mode": mode, "basis": "Synthetic"},)}
    )
    gaps = PcbZoneThermalGapMap.model_validate(
        {
            "requirements": (
                {"zone_uuid": ZONE.upper(), "minimum_gap_nm": 200_000, "basis": "Synthetic"},
            )
        }
    )
    widths = PcbZoneThermalWidthMap.model_validate(
        {"requirements": ({"zone_uuid": ZONE, "minimum_width_nm": 250_000, "basis": "Synthetic"},)}
    )
    for field, value in (
        ("pcb_zone_thermal_gap_map", gaps),
        ("pcb_zone_thermal_width_map", widths),
    ):
        policy = {"pcb_zone_pad_connection_map": connections, field: value}
        if mode in {"thermal", "tht_thermal"}:
            assert DesignLintPolicy.model_validate(policy)
        else:
            with pytest.raises(ValidationError, match="thermal geometry conflicts"):
                DesignLintPolicy.model_validate(policy)


@pytest.mark.parametrize(
    ("field", "setting"),
    [
        ("pcb_zone_hatch_border_map", {"algorithm": "min_thickness"}),
        ("pcb_zone_hatch_gap_map", {"minimum_gap_nm": 200_000}),
        ("pcb_zone_hatch_hole_area_map", {"minimum_area_nm2": 100_000}),
        ("pcb_zone_hatch_orientation_map", {"orientation_udeg": 90_000_000}),
        ("pcb_zone_hatch_smoothing_map", {"level": 2}),
        ("pcb_zone_hatch_smoothing_value_map", {"value_ppm": 500_000}),
        ("pcb_zone_hatch_thickness_map", {"minimum_thickness_nm": 200_000}),
    ],
)
def test_hatch_requirements_cannot_target_polygon_zones(
    field: str, setting: dict[str, object]
) -> None:
    requirement = {"zone_uuid": ZONE, "basis": "Synthetic", **setting}
    for mode in ("hatch", "polygons"):
        policy = {
            "pcb_zone_fill_mode_map": {
                "requirements": ({"zone_uuid": ZONE.upper(), "mode": mode, "basis": "Synthetic"},)
            },
            field: {"requirements": (requirement,)},
        }
        if mode == "hatch":
            assert DesignLintPolicy.model_validate(policy)
        else:
            with pytest.raises(ValidationError, match="require hatch fill mode"):
                DesignLintPolicy.model_validate(policy)
