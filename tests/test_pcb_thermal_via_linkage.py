"""Verify spatial grouping of counted thermal vias."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_thermal_via_coverage import evaluate_pcb_thermal_via_requirement
from kicad_tooling.hwrepo.pcb_thermal_via_linkage import thermal_via_group_sizes
from tests.pcb_thermal_via_support import requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage"),
]


def test_via_groups_use_transitive_inclusive_links() -> None:
    points = ((0, 0), (300_000, 400_000), (600_000, 800_000), (600_000, 800_000))
    assert thermal_via_group_sizes(points, 500) == (3,)
    assert thermal_via_group_sizes(points, 499) == (1, 1, 1)
    assert thermal_via_group_sizes(points[::-1], 500) == (3,)
    assert thermal_via_group_sizes((), 500) == ()


def test_spatially_separate_vias_fail_and_saved_groups_are_checked() -> None:
    observed = snapshot(connected_offsets_nm=((500_000, 0), (-500_000, 0)))
    req = requirement().model_copy(update={"maximum_via_link_um": 1000})
    nets = {("u1", "1"): "PGND"}
    control = evaluate_pcb_thermal_via_requirement(req, observed, nets)
    assert control.status == "COMPLETE"
    assert control.via_group_sizes == (2,)
    fault = evaluate_pcb_thermal_via_requirement(
        req.model_copy(update={"maximum_via_link_um": 999}), observed, nets
    )
    assert fault.status == "INCOMPLETE"
    assert fault.via_group_sizes == (1, 1)
    with pytest.raises(ValidationError, match="group sizes"):
        type(fault).model_validate({**fault.model_dump(), "via_group_sizes": (2,)})
    with pytest.raises(ValidationError, match="one spatial via group"):
        type(fault).model_validate({**fault.model_dump(), "status": "COMPLETE", "issues": ()})
