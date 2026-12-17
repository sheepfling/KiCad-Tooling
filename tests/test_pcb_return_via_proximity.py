"""Per-endpoint native return-via center proximity."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("maximum", "status"), ((5, "PASS"), (4, "FAIL")))
def test_endpoint_proximity_uses_exact_distance(maximum: int, status: str) -> None:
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
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        (
            pad("J1.7", connected=group, connected_vias=(via.id,), positions_nm=((3, 4),)),
            pad("J2.7", connected=group, connected_vias=(via.id,), positions_nm=((0, 0),)),
        ),
        vias=(via,),
    )
    limits = PcbReturnViaLimits(basis="Synthetic proximity", maximum_endpoint_distance_nm=maximum)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    checks = checks_for(requirement, evidence)
    prefix = "pcb-return-paths/pwm-return/vias/endpoint-distance"
    assert checks[f"{prefix}/J1.7"].status == status
    assert checks[f"{prefix}/J2.7"].status == "PASS"
    stale = evidence.model_copy(update={"zones_refilled": False})
    assert checks_for(requirement, stale)["pcb-return-paths/pwm-return/vias"].status == "NOT_RUN"


def test_no_matching_via_cannot_pass_proximity() -> None:
    limits = PcbReturnViaLimits(basis="Synthetic proximity", maximum_endpoint_distance_nm=100)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(tuple(pad(item, connected=group) for item in group))
    checks = checks_for(requirement, evidence)
    assert checks["pcb-return-paths/pwm-return/vias/endpoint-distance/J1.7"].status == "NOT_RUN"
