"""Synthetic geometry limits for reviewed PCB return vias."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_via_limits_require_a_reviewed_dimension() -> None:
    with pytest.raises(ValidationError, match="at least one reviewed dimension"):
        PcbReturnViaLimits(basis="Synthetic fabrication limit")


@pytest.mark.parametrize(("annular_nm", "expected"), ((250_000, "PASS"), (250_001, "FAIL")))
def test_return_via_annular_boundary(annular_nm: int, expected: str) -> None:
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
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(
            domain().model_copy(
                update={
                    "via_limits": PcbReturnViaLimits(
                        basis="Synthetic nominal fabrication limits",
                        minimum_diameter_nm=800_000,
                        minimum_drill_nm=300_000,
                        minimum_annular_width_nm=annular_nm,
                    )
                }
            ),
        ),
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group),
        vias=(via,),
    )
    checks = checks_for(requirement, evidence)
    assert checks[f"pcb-return-paths/pwm-return/vias/{via.id}"].status == expected
    stale = evidence.model_copy(update={"zones_refilled": False})
    assert checks_for(requirement, stale)["pcb-return-paths/pwm-return/vias"].status == "NOT_RUN"


def test_unrelated_via_cannot_satisfy_return_limit() -> None:
    limits = PcbReturnViaLimits(
        basis="Synthetic via requirement", kind="micro", minimum_drill_nm=100
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(domain().model_copy(update={"via_limits": limits}),),
    )
    evidence = snapshot((pad("J1.7"), pad("J2.7")))
    assert checks_for(requirement, evidence)["pcb-return-paths/pwm-return/vias"].status == "NOT_RUN"
