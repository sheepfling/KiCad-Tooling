"""Compare bounded via-loss cuts with independently enumerated Hall subsets."""

from itertools import combinations
from random import Random

import pytest

from kicad_tooling.hwrepo.pcb_return_via_loss_cut import _forced_cut, pcb_return_via_loss_cut
from kicad_tooling.hwrepo.pcb_return_via_multiple_loss import pcb_return_via_multiple_loss
from tests.design_lint_fixtures.pcb_return_paths import pad, snapshot
from tests.design_lint_fixtures.pcb_return_vias import synthetic_return_vias

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_forced_cuts_match_subset_oracle() -> None:
    random = Random(41)
    for _ in range(100):
        count, centers = random.randint(1, 6), random.randint(0, 8)
        neighbors = [
            [center for center in range(centers) if random.randrange(2)] for _ in range(count)
        ]
        demands = [random.randint(1, 3) for _ in range(count)]
        for root in range(count):
            expected = min(
                len({center for index in subset for center in neighbors[index]})
                - sum(demands[index] for index in subset)
                for size in range(1, count + 1)
                for subset in combinations(range(count), size)
                if root in subset
            )
            slack, subset = _forced_cut(neighbors, demands, centers, root)
            assert slack == expected
            assert root in subset


def test_missing_physical_pad_center_withholds_cut() -> None:
    evidence = snapshot((pad("J1.7", positions_nm=((0, 0),), physical_count=2),))
    result = pcb_return_via_loss_cut("test", evidence, ("J1.7",), [], 100, 1, {}, {}, False, 2)
    assert result.status == "NOT_RUN"


def test_cut_detects_local_bottleneck_despite_large_bank() -> None:
    vias = synthetic_return_vias((0, 1, 2, *range(100, 130)))
    evidence = snapshot((pad("J1.7", positions_nm=((0, 0),)),))
    result = pcb_return_via_loss_cut("test", evidence, ("J1.7",), vias, 3, 1, {}, {}, False, 3)
    assert result.status == "FAIL"
    assert "J1.7" in result.detail

    result = pcb_return_via_multiple_loss("test", evidence, ("J1.7",), vias, 3, 1, {}, {}, False, 3)
    assert result.status == "FAIL"
    assert "spare" in result.detail


def test_cut_budget_withholds_result() -> None:
    vias = synthetic_return_vias(tuple(range(100)))
    endpoints = tuple(f"J{index}.7" for index in range(70))
    evidence = snapshot(tuple(pad(endpoint) for endpoint in endpoints))
    result = pcb_return_via_loss_cut("test", evidence, endpoints, vias, 100, 1, {}, {}, False, 2)
    assert result.status == "NOT_RUN"
