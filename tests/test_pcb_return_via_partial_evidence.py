"""Independent drill failures remain visible when layer widths are missing."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("minimum", "status"), ((300_000, "NOT_RUN"), (300_001, "FAIL")))
def test_missing_widths_do_not_hide_drill_failure(minimum: int, status: str) -> None:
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
    limits = PcbReturnViaLimits(
        basis="Synthetic reviewed dimensions",
        minimum_drill_nm=minimum,
        minimum_annular_width_nm=100_000,
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group), vias=(via,)
    )
    check = checks_for(requirement, evidence)[f"pcb-return-paths/pwm-return/vias/{via.id}"]
    assert check.status == status
    assert "Layer-specific" in check.detail
    assert ("drill below minimum" in check.detail) == (status == "FAIL")
