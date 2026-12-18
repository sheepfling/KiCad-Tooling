"""Check endpoint allocation after loss of one distinct via center."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_allocation_survival import (
    pcb_return_via_allocation_survival,
)
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _vias(points: tuple[int, ...]) -> list[PcbViaObservation]:
    return [
        PcbViaObservation(
            id=f"{index:064x}",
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
        for index, x in enumerate(points)
    ]


@pytest.mark.parametrize(
    ("points", "status"), (((0, 5), "FAIL"), ((0, 5, 10), "PASS"), ((0, 0, 5), "FAIL"))
)
def test_single_loss_allocation(points: tuple[int, ...], status: str) -> None:
    vias = _vias(points)
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=tuple(v.id for v in vias)) for p in group),
        vias=tuple(vias),
    )
    result = pcb_return_via_allocation_survival("vias", evidence, group, vias, 100, 1, {}, {}, True)
    assert result.status == status
    assert result == pcb_return_via_allocation_survival(
        "vias", evidence, group, vias[::-1], 100, 1, {}, {}, True
    )


def test_survival_requires_allocation_and_runs_in_contract() -> None:
    with pytest.raises(ValidationError, match="requires distinct"):
        PcbReturnViaLimits(basis="Synthetic", require_single_loss_endpoint_via_allocation=True)
    limits = PcbReturnViaLimits(
        basis="Synthetic",
        maximum_endpoint_distance_nm=100,
        minimum_endpoint_via_count=1,
        require_distinct_endpoint_via_allocation=True,
        require_single_loss_endpoint_via_allocation=True,
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    vias = _vias((0, 5))
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=tuple(v.id for v in vias)) for p in group),
        vias=tuple(vias),
    )
    checks = checks_for(spec, evidence)
    prefix = "pcb-return-paths/pwm-return/vias"
    assert checks[f"{prefix}/distinct-endpoint-via-allocation"].status == "PASS"
    assert checks[f"{prefix}/single-loss-endpoint-via-allocation"].status == "FAIL"
