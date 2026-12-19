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
