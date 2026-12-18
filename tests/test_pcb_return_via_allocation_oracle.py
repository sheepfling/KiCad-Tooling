"""Compare geometric via allocation against exhaustive small synthetic cases."""

from itertools import combinations, product

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_via_allocation import pcb_return_via_allocation
from tests.design_lint_fixtures.pcb_return_paths import pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _possible(
    pads: tuple[tuple[int, int], ...], centers: tuple[tuple[int, int], ...], radius: int, count: int
) -> bool:
    if not pads:
        return True
    x, y = pads[0]
    eligible = tuple(
        i for i, (cx, cy) in enumerate(centers) if (cx - x) ** 2 + (cy - y) ** 2 <= radius**2
    )
    return any(
        _possible(
            pads[1:],
            tuple(center for i, center in enumerate(centers) if i not in chosen),
            radius,
            count,
        )
        for chosen in combinations(eligible, count)
    )


def test_small_allocations_match_exhaustive_oracle() -> None:
    points = ((0, 0), (2, 0), (4, 0), (2, 2))
    endpoints = ("J1.1", "J2.1", "J3.1")
    for pad_points in product(points, repeat=3):
        evidence = snapshot(
            tuple(
                pad(name, positions_nm=(point,))
                for name, point in zip(endpoints, pad_points, strict=True)
            )
        )
        for center_points in combinations(points, 3):
            vias = [
                PcbViaObservation(
                    id=f"{index + 1:064x}",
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
                for index, (x, y) in enumerate(center_points)
            ]
            for radius in (1, 2, 3):
                for count in (1, 2):
                    expected = _possible(pad_points, center_points, radius, count)
                    result = pcb_return_via_allocation(
                        "test", evidence, endpoints, vias, radius, count
                    )
                    assert (result.status == "PASS") == expected, (
                        pad_points,
                        center_points,
                        radius,
                        count,
                    )
