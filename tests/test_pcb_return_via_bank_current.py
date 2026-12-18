"""Reviewed return-via banks require sufficient allocated capacity."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_via_bank_current import ViaBankCurrentScope
from kicad_tooling.hwrepo.pcb_via_dc_loss import PcbViaDcLossLimit
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot
from tests.test_pcb_return_via_barrel import screen

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _scope(current: float) -> ViaBankCurrentScope:
    return ViaBankCurrentScope(
        maximum_bank_current_a=current,
        allowable_current_per_via_a=1,
        current_basis="Synthetic bank load",
        allocation_basis="Synthetic equal allocation including margin",
    )


@pytest.mark.parametrize(("current", "expected"), [(2, "PASS"), (2.01, "FAIL")])
def test_distinct_via_bank_capacity(current: float, expected: str) -> None:
    vias = tuple(
        PcbViaObservation(
            id=identifier * 64,
            net="0V_PWM",
            x_nm=x,
            y_nm=0,
            start_layer="F.Cu",
            end_layer="B.Cu",
            diameter_nm=800_000,
            drill_nm=300_000,
            kind="through",
            multiplicity=1,
        )
        for identifier, x in (("a", 0), ("b", 1_000_000))
    )
    limits = PcbReturnViaLimits(basis="Synthetic", bank_current=_scope(current))
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=tuple(v.id for v in vias)) for p in group),
        vias=vias,
    )
    assert (
        checks_for(requirement, evidence)["pcb-return-paths/pwm-return/vias/bank-current"].status
        == expected
    )


def test_bank_allocation_cannot_exceed_barrel_scope() -> None:
    with pytest.raises(ValidationError, match="exceeds the reviewed barrel"):
        PcbReturnViaLimits(basis="Synthetic", bank_current=_scope(1), barrel_screen=screen(0.5))


def test_barrel_loss_failure_excludes_via_from_bank_capacity() -> None:
    loss = PcbViaDcLossLimit(
        basis="Synthetic loss limit",
        maximum_resistivity_nanoohm_m=20,
        maximum_barrel_length_um=1000,
        maximum_drop_v=0.0008,
    )
    barrel = screen(1).model_copy(update={"dc_loss_limit": loss})
    assert barrel.satisfied(300_000)
    assert not barrel.bank_eligible(300_000)
    assert barrel.bank_eligible(500_000)
