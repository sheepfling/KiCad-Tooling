"""Reviewed radial loss in nominal return-via annular screening."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("loss", "expected"), ((50_000, "PASS"), (50_001, "FAIL")))
def test_reviewed_radial_loss_applies_at_narrowest_layer(loss, expected):
    via = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=1,
        y_nm=1,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
        layer_widths=(
            PcbViaLayerWidth(layer="F.Cu", diameter_nm=800_000),
            PcbViaLayerWidth(layer="In1.Cu", diameter_nm=700_000),
            PcbViaLayerWidth(layer="B.Cu", diameter_nm=800_000),
        ),
    )
    limits = PcbReturnViaLimits(
        basis="Synthetic reviewed radial loss allowance per side",
        minimum_annular_width_nm=150_000,
        maximum_annular_radial_loss_nm=loss,
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(domain().model_copy(update={"via_limits": limits}),),
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=(via.id,)) for p in group), vias=(via,)
    )
    check = checks_for(requirement, evidence)[f"pcb-return-paths/pwm-return/vias/{via.id}"]
    assert check.status == expected
    assert str(loss) in check.detail


def test_radial_loss_requires_annular_requirement():
    with pytest.raises(ValidationError, match="requires a reviewed minimum annular width"):
        PcbReturnViaLimits(basis="Synthetic", minimum_count=1, maximum_annular_radial_loss_nm=1)
