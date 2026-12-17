"""Check authored nearest connected thermal-via distance."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_thermal_via_coverage import evaluate_pcb_thermal_via_requirement
from kicad_tooling.hwrepo.pcb_thermal_via_spread import nearest_via_center_distance_squared
from tests.pcb_thermal_via_support import requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage"),
]


def test_nearest_thermal_via_limit_includes_exact_boundary() -> None:
    observed = snapshot(connected_offsets_nm=((500_000, 0), (-500_000, 0)))
    nets = {("u1", "1"): "PGND"}
    req = requirement().model_copy(update={"maximum_nearest_via_distance_um": 500})
    control = evaluate_pcb_thermal_via_requirement(req, observed, nets)
    assert control.status == "COMPLETE"
    assert control.nearest_via_distance_squared_nm2 == 500_000**2
    fault = evaluate_pcb_thermal_via_requirement(
        req.model_copy(update={"maximum_nearest_via_distance_um": 499}), observed, nets
    )
    assert fault.status == "INCOMPLETE"
    assert any("center distance" in issue for issue in fault.issues)
    with pytest.raises(ValidationError, match="nearest via limit"):
        type(control).model_validate(
            {**control.model_dump(), "maximum_nearest_via_distance_um": 499}
        )
    with pytest.raises(ValidationError, match="match retained centers"):
        type(control).model_validate(
            {**control.model_dump(), "nearest_via_distance_squared_nm2": 0}
        )


def test_nearest_distance_uses_only_counted_vias_and_exact_squared_geometry() -> None:
    observed = snapshot(
        connected_offsets_nm=((300_000, 400_001),), unconnected_offsets_nm=((0, 0),)
    )
    req = requirement(minimum=1).model_copy(update={"maximum_nearest_via_distance_um": 500})
    result = evaluate_pcb_thermal_via_requirement(req, observed, {("u1", "1"): "PGND"})
    assert result.status == "INCOMPLETE"
    assert result.nearest_via_distance_squared_nm2 == 300_000**2 + 400_001**2
    assert nearest_via_center_distance_squared((), (0, 0)) is None


def test_inner_via_count_requires_distinct_centers_inside_inclusive_radius() -> None:
    observed = snapshot(
        connected_offsets_nm=((300_000, 400_000), (-500_001, 0), (300_000, 400_000))
    )
    req = requirement(minimum=2).model_copy(
        update={"inner_via_radius_um": 500, "minimum_inner_vias": 2}
    )
    fault = evaluate_pcb_thermal_via_requirement(req, observed, {("u1", "1"): "PGND"})
    assert fault.status == "INCOMPLETE"
    assert fault.inner_via_count == 1
    control = evaluate_pcb_thermal_via_requirement(
        req.model_copy(update={"minimum_inner_vias": 1}), observed, {("u1", "1"): "PGND"}
    )
    assert control.status == "COMPLETE"
    with pytest.raises(ValidationError, match="count must match"):
        type(control).model_validate({**control.model_dump(), "inner_via_count": 2})
    with pytest.raises(ValidationError, match="inner via count"):
        type(fault).model_validate({**fault.model_dump(), "status": "COMPLETE", "issues": ()})


@pytest.mark.parametrize(
    "changes",
    (
        {"inner_via_radius_um": 500},
        {"minimum_inner_vias": 1},
        {"inner_via_radius_um": 1001, "minimum_inner_vias": 1},
        {"inner_via_radius_um": 499, "minimum_radius_um": 500, "minimum_inner_vias": 1},
    ),
)
def test_inner_via_requirement_rejects_incomplete_or_outside_annulus(
    changes: dict[str, int],
) -> None:
    req = requirement()
    with pytest.raises(ValidationError, match="Inner thermal-via"):
        type(req).model_validate({**req.model_dump(), **changes})
