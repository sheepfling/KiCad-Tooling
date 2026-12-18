"""Reviewed return-via banks require sufficient allocated capacity."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_via_bank_current import (
    ViaBankCurrentScope,
    via_bank_surviving_current_check,
)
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


@pytest.mark.parametrize(("current", "status"), ((1, "PASS"), (1.01, "FAIL")))
def test_surviving_bank_capacity(current: float, status: str) -> None:
    scope = _scope(current).model_copy(update={"unavailable_center_count": 1})
    centers = {(0, 0), (5, 0)}
    result = via_bank_surviving_current_check(scope, "vias", centers)
    assert result is not None and result.status == status
    assert via_bank_surviving_current_check(_scope(current), "vias", centers) is None
    empty = via_bank_surviving_current_check(scope, "vias", set())
    assert empty is not None and empty.status == "FAIL"


def test_survival_policy_runs_with_bank_contract() -> None:
    via = PcbViaObservation(
        id="a" * 64,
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
        basis="Synthetic", bank_current=_scope(1).model_copy(update={"unavailable_center_count": 1})
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=(via.id,)) for p in group), vias=(via,)
    )
    rows = checks_for(requirement, evidence)
    prefix = "pcb-return-paths/pwm-return/vias"
    assert rows[f"{prefix}/bank-current"].status == "PASS"
    assert rows[f"{prefix}/surviving-bank-current"].status == "FAIL"
