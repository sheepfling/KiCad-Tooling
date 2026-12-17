"""Exact physical spacing of reviewed return via centers."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("minimum", "expected"), ((5, "PASS"), (6, "FAIL")))
def test_return_via_spacing_uses_exact_squared_distance(minimum: int, expected: str) -> None:
    first = PcbViaObservation(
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
    second = first.model_copy(update={"id": "e" * 64, "x_nm": 3, "y_nm": 4})
    duplicate = first.model_copy(update={"id": "f" * 64, "diameter_nm": 900_000})
    limits = PcbReturnViaLimits(basis="Synthetic spacing", minimum_center_spacing_nm=minimum)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(
            pad(item, connected=group, connected_vias=(first.id, second.id, duplicate.id))
            for item in group
        ),
        vias=(first, second, duplicate),
    )
    key = "pcb-return-paths/pwm-return/vias/center-spacing"
    assert checks_for(requirement, evidence)[key].status == expected
    coincident = snapshot(
        tuple(
            pad(item, connected=group, connected_vias=(first.id, duplicate.id)) for item in group
        ),
        vias=(first, duplicate),
    )
    assert checks_for(requirement, coincident)[key].status == "NOT_RUN"
    stale = evidence.model_copy(update={"zones_refilled": False})
    assert checks_for(requirement, stale)["pcb-return-paths/pwm-return/vias"].status == "NOT_RUN"
