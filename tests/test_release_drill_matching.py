"""Exercise bounded and deterministic drill coordinate matching."""

import itertools

import pytest

from kicad_tooling.hwrepo.release_drill_matching import match_drill_locations
from kicad_tooling.hwrepo.release_drill_spatial_index import DrillPointIndex

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def test_index_includes_boundary_across_negative_cells() -> None:
    index = DrillPointIndex(((-5, 0), (0, 0), (1, 0), (6, 0)), 5)
    assert index.nearby((0, 0)) == ((0, 0), (1, 0), (-5, 0))
    with pytest.raises(ValueError):
        DrillPointIndex((), 0)


def test_matching_uses_augmenting_paths() -> None:
    expected = {(0, 0): 1, (4, 0): 1}
    hits = {(-4, 0): (1, 1), (1, 0): (1, 1)}
    missing, extra, matches = match_drill_locations(expected, hits, 4)
    assert not missing and not extra
    assert matches == (((0, 0), (-4, 0)), ((4, 0), (1, 0)))
    assert match_drill_locations(dict(reversed(tuple(expected.items()))), hits, 4)[2] == matches


def test_matching_long_chain_avoids_recursion_limit() -> None:
    count = 1100
    expected = {(i * 4, 0): 1 for i in range(count)}
    hits = {((i * 4) - 2, 0): (1, 1) for i in range(count)}
    missing, extra, matches = match_drill_locations(expected, hits, 3)
    assert not missing and not extra
    assert len(matches) == count


def test_small_matchings_have_maximum_cardinality() -> None:
    points = ((0, 0), (2, 0), (4, 0), (6, 0))
    for size in range(1, len(points) + 1):
        for selection in itertools.combinations(points, size):
            expected = dict.fromkeys(selection, 1)
            for chosen in itertools.combinations(points, size):
                hits: dict[tuple[int, int], tuple[int, int]] = dict.fromkeys(chosen, (1, 1))
                maximum = max(
                    sum(abs(a[0] - b[0]) <= 2 for a, b in zip(selection, perm, strict=True))
                    for perm in itertools.permutations(chosen)
                )
                missing, _, _ = match_drill_locations(expected, hits, 2)
                assert size - len(missing) == maximum
