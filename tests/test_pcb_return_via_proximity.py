"""Per-endpoint native return-via center proximity."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_via_barrel_screen import PcbViaBarrelScreen
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("maximum", "status"), ((5, "PASS"), (4, "FAIL")))
def test_endpoint_proximity_uses_exact_distance(maximum: int, status: str) -> None:
    via = PcbViaObservation(
        id="d" * 64,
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
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        (
            pad("J1.7", connected=group, connected_vias=(via.id,), positions_nm=((3, 4),)),
            pad("J2.7", connected=group, connected_vias=(via.id,), positions_nm=((0, 0),)),
        ),
        vias=(via,),
    )
    limits = PcbReturnViaLimits(basis="Synthetic proximity", maximum_endpoint_distance_nm=maximum)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    checks = checks_for(requirement, evidence)
    prefix = "pcb-return-paths/pwm-return/vias/endpoint-distance"
    assert checks[f"{prefix}/J1.7"].status == status
    assert checks[f"{prefix}/J2.7"].status == "PASS"
    stale = evidence.model_copy(update={"zones_refilled": False})
    assert checks_for(requirement, stale)["pcb-return-paths/pwm-return/vias"].status == "NOT_RUN"


def test_no_matching_via_cannot_pass_proximity() -> None:
    limits = PcbReturnViaLimits(basis="Synthetic proximity", maximum_endpoint_distance_nm=100)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(tuple(pad(item, connected=group) for item in group))
    checks = checks_for(requirement, evidence)
    assert checks["pcb-return-paths/pwm-return/vias/endpoint-distance/J1.7"].status == "NOT_RUN"


@pytest.mark.parametrize("physical_count", (None, 2))
def test_coincident_or_unknown_physical_pads_withhold_proximity(
    physical_count: int | None,
) -> None:
    from kicad_tooling.hwrepo.pcb_return_via_proximity import pcb_return_via_proximity

    via = PcbViaObservation(
        id="d" * 64,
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
    observed = pad("J1.7").model_copy(update={"physical_count": physical_count})
    checks = pcb_return_via_proximity("test", snapshot((observed,)), ("J1.7",), [via], 100, 1)
    assert all(check.status == "NOT_RUN" for check in checks)


def test_endpoint_count_requires_distinct_centers_within_radius() -> None:
    from kicad_tooling.hwrepo.pcb_return_via_proximity import pcb_return_via_proximity

    base = PcbViaObservation(
        id="d" * 64,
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
    vias = [
        base,
        base.model_copy(update={"id": "e" * 64}),
        base.model_copy(update={"id": "f" * 64, "x_nm": 3, "y_nm": 4}),
    ]
    evidence = snapshot((pad("J1.7", positions_nm=((0, 0),)),))
    for radius, expected in ((4, "FAIL"), (5, "PASS")):
        checks = pcb_return_via_proximity("test", evidence, ("J1.7",), vias, radius, 2)
        assert (
            next(check for check in checks if "endpoint-via-count" in check.id).status == expected
        )
    with pytest.raises(ValidationError, match="requires a reviewed maximum"):
        PcbReturnViaLimits(basis="Synthetic", minimum_endpoint_via_count=2)


def test_endpoint_count_uses_connected_matching_vias() -> None:
    via = PcbViaObservation(
        id="d" * 64,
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
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group), vias=(via,)
    )
    limits = PcbReturnViaLimits(
        basis="Synthetic", maximum_endpoint_distance_nm=100, minimum_endpoint_via_count=2
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    checks = checks_for(requirement, evidence)
    assert checks["pcb-return-paths/pwm-return/vias/endpoint-distance/J1.7"].status == "PASS"
    count = checks["pcb-return-paths/pwm-return/vias/endpoint-via-count/J1.7"]
    assert count.status == "FAIL"
    assert "First centers (nm): [(0, 0)]" in count.detail


def test_endpoint_count_can_exclude_barrel_ineligible_vias() -> None:
    via = PcbViaObservation(
        id="d" * 64,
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
    screen = PcbViaBarrelScreen(
        basis="Synthetic barrel",
        conditions="Uniform DC",
        maximum_current_per_via_a=2.16,
        minimum_radial_plating_nm=25_000,
        maximum_bore_reduction_nm=50_000,
        maximum_current_density_a_per_mm2=100,
    )
    limits = PcbReturnViaLimits(
        basis="Synthetic",
        maximum_endpoint_distance_nm=100,
        minimum_endpoint_via_count=1,
        require_endpoint_via_barrel_eligibility=True,
        barrel_screen=screen,
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group), vias=(via,)
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    checks = checks_for(requirement, evidence)
    assert checks["pcb-return-paths/pwm-return/vias/endpoint-distance/J1.7"].status == "PASS"
    assert checks["pcb-return-paths/pwm-return/vias/endpoint-via-count/J1.7"].status == "FAIL"
    with pytest.raises(ValidationError, match="requires a via count and barrel screen"):
        PcbReturnViaLimits(basis="Synthetic", require_endpoint_via_barrel_eligibility=True)
