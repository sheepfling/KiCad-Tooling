"""Geometric stitching chains reject disconnected clusters of nearby vias."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_return_via_stitch_chain import pcb_return_via_stitch_chain
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_incompatible_stitch_and_spacing_bounds_are_rejected() -> None:
    with pytest.raises(ValidationError, match="minimum spacing cannot exceed maximum stitch hop"):
        PcbReturnViaLimits(basis="Synthetic", minimum_center_spacing_nm=6, maximum_stitch_hop_nm=5)


def _vias() -> list[PcbViaObservation]:
    first = PcbViaObservation(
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
    return [
        first.model_copy(update={"id": str(index) * 64, "x_nm": x})
        for index, x in enumerate((0, 5, 10, 15), 1)
    ]


@pytest.mark.parametrize(("maximum", "status"), ((5, "PASS"), (4, "FAIL")))
def test_stitch_chain_exact_hop_boundary(maximum: int, status: str) -> None:
    vias = _vias()
    result = pcb_return_via_stitch_chain("vias", vias, maximum)
    assert result.status == status
    assert result == pcb_return_via_stitch_chain("vias", list(reversed(vias)), maximum)


def test_separate_neighbor_clusters_fail_chain() -> None:
    vias = _vias()
    vias[2] = vias[2].model_copy(update={"x_nm": 100})
    vias[3] = vias[3].model_copy(update={"x_nm": 105})
    result = pcb_return_via_stitch_chain("vias", vias, 5)
    assert result.status == "FAIL"
    assert "2 of 4" in result.detail
    assert pcb_return_via_stitch_chain("vias", [vias[0], vias[0]], 5).status == "NOT_RUN"


def test_return_contract_runs_stitch_chain() -> None:
    vias = _vias()
    limits = PcbReturnViaLimits(basis="Synthetic stitch hop", maximum_stitch_hop_nm=5)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(
            pad(item, connected=group, connected_vias=tuple(v.id for v in vias)) for item in group
        ),
        vias=tuple(vias),
    )
    assert (
        checks_for(requirement, evidence)["pcb-return-paths/pwm-return/vias/stitch-chain"].status
        == "PASS"
    )
