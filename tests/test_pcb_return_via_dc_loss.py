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


def test_loss_measurement_uses_the_same_bound_as_the_limit() -> None:
    loss = PcbViaDcLossLimit(
        basis="Synthetic material",
        maximum_resistivity_nanoohm_m=20,
        maximum_barrel_length_um=1000,
        maximum_drop_v=0.002,
    )
    area = Fraction(20_000_000_000)
    assert loss.resistance_bound(area) == Fraction(1, 1000)
    assert loss.measurement_text(area, 2) == "0.001 ohm, 0.002 V, 0.004 W"
    assert loss.measurement_text(None, 2) == "unavailable"
    assert loss.measurement_text(Fraction(0), 2) == "unavailable"


def test_loss_only_barrel_requires_a_limit_and_controls_bank_credit() -> None:
    data = {
        "basis": "Synthetic barrel",
        "conditions": "Uniform DC",
        "maximum_current_per_via_a": 2,
        "minimum_radial_plating_nm": 25_000,
        "maximum_bore_reduction_nm": 50_000,
    }
    with pytest.raises(ValidationError, match="requires a density or DC loss limit"):
        PcbViaBarrelScreen.model_validate(data)
    loss = PcbViaDcLossLimit(
        basis="Synthetic material",
        maximum_resistivity_nanoohm_m=20,
        maximum_barrel_length_um=1000,
        maximum_drop_v=0.0015,
    )
    screen = PcbViaBarrelScreen.model_validate({**data, "dc_loss_limit": loss})
    assert screen.satisfied(500_000)
    assert not screen.bank_eligible(300_000)
    assert not screen.satisfied(50_000)
    assert not screen.density_satisfied(500_000)


@pytest.mark.parametrize(("drop", "status"), ((0.002, "PASS"), (0.001, "FAIL")))
@pytest.mark.parametrize("density", (True, False))
def test_return_via_dc_loss_uses_observed_drill(drop: float, status: str, density: bool) -> None:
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
        maximum_current_density_a_per_mm2=100 if density else None,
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
    checks = checks_for(requirement, evidence)
    assert (f"pcb-return-paths/pwm-return/vias/barrel-current/{via.id}" in checks) == density
    assert checks[f"pcb-return-paths/pwm-return/vias/barrel-dc-loss/{via.id}"].status == status
