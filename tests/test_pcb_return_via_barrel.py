"""Reviewed per-via DC barrel cross-section screening."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_via_barrel_screen import PcbViaBarrelScreen
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def screen(current: float) -> PcbViaBarrelScreen:
    return PcbViaBarrelScreen(
        basis="Synthetic reviewed barrel",
        conditions="Uniform DC current at reviewed temperature",
        maximum_current_per_via_a=current,
        minimum_radial_plating_nm=25_000,
        maximum_bore_reduction_nm=50_000,
        maximum_current_density_a_per_mm2=100,
    )


@pytest.mark.parametrize(("current", "status"), ((2.15, "PASS"), (2.16, "FAIL")))
def test_via_barrel_current_screen(current: float, status: str) -> None:
    via = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=0,
        y_nm=0,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    limits = PcbReturnViaLimits(basis="Synthetic", barrel_screen=screen(current))
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=(via.id,)) for p in group), vias=(via,)
    )
    check = checks_for(requirement, evidence)[
        f"pcb-return-paths/pwm-return/vias/barrel-current/{via.id}"
    ]
    assert check.status == status


def test_barrel_area_and_invalid_bore() -> None:
    spec = screen(1)
    area = spec.area_nm2(300_000)
    assert area is not None and Fraction(21_598_000_000) < area < Fraction(21_599_000_000)
    assert spec.area_nm2(50_000) is None
    assert not spec.satisfied(50_000)
    assert spec.density_text(300_000) == "46.2996 A/mm²"
    assert spec.density_text(50_000) == "unavailable"
    with pytest.raises(ValidationError):
        spec.model_validate({**spec.model_dump(), "minimum_radial_plating_nm": 0})
