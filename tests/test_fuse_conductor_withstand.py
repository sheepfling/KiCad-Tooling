"""Check reviewed adiabatic conductor withstand against fuse coordination."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_clearing_models import FuseConductorWithstand
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("area", "expected"), ((1.0, "PASS"), (0.999, "FAIL")))
def test_conductor_bound_is_inclusive(area, expected):
    conductor = FuseConductorWithstand(
        minimum_cross_section_mm2=area,
        minimum_k_a_sqrt_s_per_mm2=10,
        basis="Synthetic material and temperature review",
    )
    coordination = clearing().model_copy(
        update={"minimum_withstand_a2s": 100.0, "conductor_withstand": conductor}
    )
    rating = fuse_rating().model_copy(update={"clearing": coordination})
    checks = component_power_rating_checks(fuse_spec(rating), fuse_netlist())
    check = next(c for c in checks if c.id.endswith("/fuse-conductor-withstand"))
    assert check.status == expected
    checks = component_power_rating_checks(
        fuse_spec(rating), fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    )
    assert (
        next(c for c in checks if c.id.endswith("/fuse-conductor-withstand")).status
        == "NOT_APPLICABLE"
    )
