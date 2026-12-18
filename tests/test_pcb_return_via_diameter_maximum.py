"""Reviewed maximum diameter uses the widest native copper layer."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("maximum", "status"), ((900_000, "PASS"), (899_999, "FAIL")))
def test_maximum_diameter_uses_widest_layer(maximum: int, status: str) -> None:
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
        layer_widths=(
            PcbViaLayerWidth(layer="F.Cu", diameter_nm=800_000),
            PcbViaLayerWidth(layer="In1.Cu", diameter_nm=900_000),
            PcbViaLayerWidth(layer="B.Cu", diameter_nm=800_000),
        ),
    )
    limits = PcbReturnViaLimits(basis="Synthetic diameter limit", maximum_diameter_nm=maximum)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group), vias=(via,)
    )
    check = checks_for(requirement, evidence)[f"pcb-return-paths/pwm-return/vias/{via.id}"]
    assert check.status == status
    assert ("diameter above reviewed maximum" in check.detail) == (status == "FAIL")


def test_inverted_diameter_limits_are_rejected() -> None:
    with pytest.raises(ValidationError, match="diameter minimum cannot exceed"):
        PcbReturnViaLimits(basis="Synthetic", minimum_diameter_nm=301, maximum_diameter_nm=300)
