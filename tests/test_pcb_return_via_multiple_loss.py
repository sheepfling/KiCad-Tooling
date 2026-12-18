"""Check exhaustive multiple-center allocation screens and their evidence limits."""

from itertools import combinations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_allocation import pcb_return_via_allocation
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_return_via_multiple_loss import pcb_return_via_multiple_loss
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]

ENDPOINTS = ("J1.7", "J2.7")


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


def _snapshot(vias: list[PcbViaObservation]):
    return snapshot(
        tuple(
            pad(p, connected=ENDPOINTS, connected_vias=tuple(v.id for v in vias)) for p in ENDPOINTS
        ),
        vias=tuple(vias),
    )


@pytest.mark.parametrize(
    ("points", "expected"),
    [((0, 5, 10), "FAIL"), ((0, 5, 10, 15), "PASS"), ((0, 0, 5, 10), "FAIL")],
)
def test_multiple_loss_checks_distinct_centers(points: tuple[int, ...], expected: str) -> None:
    vias = _vias(points)
    evidence = _snapshot(vias)
    result = pcb_return_via_multiple_loss(
        "vias", evidence, ENDPOINTS, vias, 100, 1, {}, {}, True, 2
    )
    assert result.status == expected
    assert result == pcb_return_via_multiple_loss(
        "vias", evidence, ENDPOINTS, vias[::-1], 100, 1, {}, {}, True, 2
    )


def test_multiple_loss_matches_removal_oracle() -> None:
    vias = _vias((0, 3, 6, 9, 12))
    evidence = _snapshot(vias)
    for radius in (1, 4, 20):
        for lost_count in (2, 3, 4):
            expected = all(
                pcb_return_via_allocation(
                    "vias",
                    evidence,
                    ENDPOINTS,
                    [v for v in vias if v.id not in lost],
                    radius,
                    1,
                    {},
                    {},
                    True,
                ).status
                == "PASS"
                for lost in combinations([v.id for v in vias], lost_count)
            )
            result = pcb_return_via_multiple_loss(
                "vias", evidence, ENDPOINTS, vias, radius, 1, {}, {}, True, lost_count
            )
            assert (result.status == "PASS") == expected


def test_multiple_loss_budget_is_unverified() -> None:
    vias = _vias(tuple(range(30)))
    result = pcb_return_via_multiple_loss(
        "vias", _snapshot(vias), ENDPOINTS, vias, 100, 1, {}, {}, True, 4
    )
    assert result.status == "NOT_RUN"
    assert "exceed" in result.detail


def test_multiple_loss_contract_requires_distinct_allocation() -> None:
    with pytest.raises(ValidationError, match="Multiple-loss"):
        PcbReturnViaLimits(basis="Synthetic", endpoint_via_loss_count=2)
    limits = PcbReturnViaLimits(
        basis="Synthetic",
        maximum_endpoint_distance_nm=100,
        minimum_endpoint_via_count=1,
        require_distinct_endpoint_via_allocation=True,
        endpoint_via_loss_count=2,
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    checks = checks_for(spec, _snapshot(_vias((0, 5, 10))))
    assert (
        checks["pcb-return-paths/pwm-return/vias/multiple-loss-endpoint-via-allocation"].status
        == "FAIL"
    )
