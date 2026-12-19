"""Reject impossible via geometry contracts at exact boundaries."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_thermal_via_aspect import ThermalViaAspectLimit
from kicad_tooling.hwrepo.pcb_thermal_via_models import PcbThermalViaRequirement
from kicad_tooling.hwrepo.pcb_via_aspect import PcbViaAspectLimit

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_return_via_annulus_and_radial_loss_fit_diameter() -> None:
    limits = {
        "basis": "Synthetic",
        "minimum_drill_nm": 300_000,
        "minimum_annular_width_nm": 100_000,
        "maximum_annular_radial_loss_nm": 25_000,
    }
    assert PcbReturnViaLimits.model_validate({**limits, "maximum_diameter_nm": 550_000})
    with pytest.raises(ValidationError, match="cannot satisfy annular"):
        PcbReturnViaLimits.model_validate({**limits, "maximum_diameter_nm": 549_999})


def test_return_via_aspect_requires_sufficient_drill() -> None:
    limits = {
        "basis": "Synthetic",
        "aspect_limit": PcbViaAspectLimit(drill_depth_um=1600, maximum_ratio_milli=8000),
    }
    assert PcbReturnViaLimits.model_validate({**limits, "maximum_drill_nm": 200_000})
    with pytest.raises(ValidationError, match="cannot satisfy annular or aspect"):
        PcbReturnViaLimits.model_validate({**limits, "maximum_drill_nm": 199_999})


def test_thermal_via_aspect_requires_sufficient_drill() -> None:
    limits = {
        "id": "thermal",
        "basis": "Synthetic",
        "reference": "U1",
        "footprint": "Synthetic:Part",
        "pad": "U1.1",
        "net": "GND",
        "minimum_connected_through_vias": 1,
        "radius_um": 1000,
        "copper_stack": ("F.Cu", "B.Cu"),
        "via_aspect_limit": ThermalViaAspectLimit(drill_depth_um=1600, maximum_ratio_milli=8000),
    }
    assert PcbThermalViaRequirement.model_validate({**limits, "maximum_via_drill_um": 200})
    with pytest.raises(ValidationError, match="cannot satisfy the aspect"):
        PcbThermalViaRequirement.model_validate({**limits, "maximum_via_drill_um": 199})
