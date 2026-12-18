"""Reviewed single-barrel DC loss boundaries and invalid contracts."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_via_barrel_screen import PcbViaBarrelScreen
from kicad_tooling.hwrepo.pcb_via_dc_loss import PcbViaDcLossLimit
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    ("drop", "loss", "expected"),
    ((0.002, 0.004, True), (0.00199, None, False), (None, 0.00399, False)),
)
def test_uniform_dc_loss_boundaries(drop: float | None, loss: float | None, expected: bool) -> None:
    limit = PcbViaDcLossLimit(
        basis="Synthetic material at operating temperature",
        maximum_resistivity_nanoohm_m=20,
        maximum_barrel_length_um=1000,
        maximum_drop_v=drop,
        maximum_loss_w=loss,
    )
    # 20 nΩ m × 1 mm / 0.02 mm² = 1 mΩ.
    assert limit.satisfied(Fraction(20_000_000_000), 2) is expected
    assert not limit.satisfied(None, 2)
    assert not limit.satisfied(Fraction(0), 2)


def test_dc_loss_requires_a_limit() -> None:
    with pytest.raises(ValidationError):
        PcbViaDcLossLimit(
            basis="Synthetic", maximum_resistivity_nanoohm_m=20, maximum_barrel_length_um=1000
        )


@pytest.mark.parametrize(("drop", "status"), ((0.002, "PASS"), (0.001, "FAIL")))
def test_return_via_dc_loss_uses_observed_drill(drop: float, status: str) -> None:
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
    loss = PcbViaDcLossLimit(
        basis="Synthetic material",
        maximum_resistivity_nanoohm_m=20,
        maximum_barrel_length_um=1000,
        maximum_drop_v=drop,
    )
    screen = PcbViaBarrelScreen(
        basis="Synthetic",
        conditions="Uniform DC",
        maximum_current_per_via_a=2.15,
        minimum_radial_plating_nm=25_000,
        maximum_bore_reduction_nm=50_000,
        maximum_current_density_a_per_mm2=100,
        dc_loss_limit=loss,
    )
    limits = PcbReturnViaLimits(basis="Synthetic", barrel_screen=screen)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=(via.id,)) for p in group), vias=(via,)
    )
    assert (
        checks_for(requirement, evidence)[
            f"pcb-return-paths/pwm-return/vias/barrel-dc-loss/{via.id}"
        ].status
        == status
    )
