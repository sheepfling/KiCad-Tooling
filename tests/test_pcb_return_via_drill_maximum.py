"""Reviewed maximum drill bounds for native return vias."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("maximum", "status"), ((300_000, "PASS"), (299_999, "FAIL")))
def test_reviewed_maximum_drill_boundary(maximum: int, status: str) -> None:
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
    limits = PcbReturnViaLimits(basis="Synthetic fabrication limit", maximum_drill_nm=maximum)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group),
        vias=(via,),
    )
    check = checks_for(requirement, evidence)[f"pcb-return-paths/pwm-return/vias/{via.id}"]
    assert check.status == status
    if status == "FAIL":
        assert "drill above reviewed maximum" in check.detail


def test_inverted_drill_limits_are_rejected() -> None:
    with pytest.raises(ValidationError, match="drill minimum cannot exceed"):
        PcbReturnViaLimits(
            basis="Synthetic fabrication limit", minimum_drill_nm=301, maximum_drill_nm=300
        )
