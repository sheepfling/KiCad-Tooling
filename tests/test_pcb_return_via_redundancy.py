"""Single-center failure screens for geometric return stitching."""

from itertools import combinations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth, PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_return_via_redundancy import pcb_return_via_redundancy
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _vias(points: tuple[tuple[int, int], ...]) -> list[PcbViaObservation]:
    return [
        PcbViaObservation(
            id=f"{index:064x}",
            net="0V_PWM",
            x_nm=x,
            y_nm=y,
            start_layer="F.Cu",
            end_layer="B.Cu",
            diameter_nm=800_000,
            drill_nm=300_000,
            kind="through",
            multiplicity=1,
        )
        for index, (x, y) in enumerate(points)
    ]


def _survives(points: tuple[tuple[int, int], ...], radius: int) -> bool:
    for removed in points:
        remaining = set(points) - {removed}
        reached = {min(remaining)}
        while True:
            expanded = reached | {
                point
                for point in remaining
                if any((point[0] - x) ** 2 + (point[1] - y) ** 2 <= radius**2 for x, y in reached)
            }
            if expanded == reached:
                break
            reached = expanded
        if reached != remaining:
            return False
    return True


def test_chain_and_cycle_are_distinguished() -> None:
    chain = _vias(((0, 0), (5, 0), (10, 0)))
    cycle = _vias(((0, 0), (5, 0), (0, 5), (5, 5)))
    result = pcb_return_via_redundancy("vias", chain, 5)
    assert result.status == "FAIL"
    assert "First bottleneck: (5, 0)" in result.detail
    assert pcb_return_via_redundancy("vias", cycle, 5).status == "PASS"
    assert result == pcb_return_via_redundancy("vias", chain[::-1], 5)


def test_distinct_centers_and_disconnected_components() -> None:
    vias = _vias(((0, 0), (0, 0), (5, 0)))
    assert pcb_return_via_redundancy("vias", vias, 5).status == "FAIL"
    separate = _vias(((0, 0), (1, 0), (20, 0), (21, 0)))
    assert pcb_return_via_redundancy("vias", separate, 5).status == "FAIL"


def test_small_geometries_against_removal_oracle() -> None:
    grid = tuple((x, y) for x in range(3) for y in range(3))
    for count in range(3, 7):
        for points in combinations(grid, count):
            for radius in (1, 2):
                result = pcb_return_via_redundancy("vias", _vias(points), radius)
                assert (result.status == "PASS") == _survives(points, radius)


def test_reviewed_option_requires_hop_and_runs_in_contract() -> None:
    with pytest.raises(ValidationError, match="Redundant stitch hops require"):
        PcbReturnViaLimits(basis="Synthetic", require_redundant_stitch_hops=True)
    limits = PcbReturnViaLimits(
        basis="Synthetic", maximum_stitch_hop_nm=5, require_redundant_stitch_hops=True
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    vias = _vias(((0, 0), (5, 0), (10, 0)))
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(
            pad(item, connected=group, connected_vias=tuple(v.id for v in vias)) for item in group
        ),
        vias=tuple(vias),
    )
    rows = checks_for(requirement, evidence)
    assert rows["pcb-return-paths/pwm-return/vias/stitch-chain"].status == "PASS"
    assert rows["pcb-return-paths/pwm-return/vias/redundant-stitch-hops"].status == "FAIL"


def test_shared_layer_redundancy_requires_layer_evidence() -> None:
    vias = _vias(((0, 0), (5, 0), (0, 5), (5, 5)))
    assert (
        pcb_return_via_redundancy("vias", vias, 5, shared_layers=True, schema_version=17).status
        == "NOT_RUN"
    )
    for index, via in enumerate(vias):
        layer = "F.Cu" if index < 2 else "B.Cu"
        vias[index] = via.model_copy(
            update={"layer_widths": (PcbViaLayerWidth(layer=layer, diameter_nm=800_000),)}
        )
    assert pcb_return_via_redundancy("vias", vias, 5).status == "PASS"
    assert (
        pcb_return_via_redundancy("vias", vias, 5, shared_layers=True, schema_version=18).status
        == "FAIL"
    )
    vias = [
        via.model_copy(
            update={"layer_widths": (PcbViaLayerWidth(layer="F.Cu", diameter_nm=800_000),)}
        )
        for via in vias
    ]
    assert (
        pcb_return_via_redundancy("vias", vias, 5, shared_layers=True, schema_version=18).status
        == "PASS"
    )
    duplicate = vias[0].model_copy(
        update={"layer_widths": (PcbViaLayerWidth(layer="B.Cu", diameter_nm=800_000),)}
    )
    assert (
        pcb_return_via_redundancy(
            "vias", [*vias, duplicate], 5, shared_layers=True, schema_version=18
        ).status
        == "NOT_RUN"
    )
