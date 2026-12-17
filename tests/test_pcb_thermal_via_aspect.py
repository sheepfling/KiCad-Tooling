"""Verify authored nominal thermal-via drill aspect limits."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_thermal_via_aspect import (
    ThermalViaAspectLimit,
    thermal_via_aspect_satisfied,
)
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import evaluate_pcb_thermal_via_requirement
from tests.pcb_thermal_via_support import requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage"),
]


def test_thermal_via_aspect_includes_exact_boundary() -> None:
    assert thermal_via_aspect_satisfied(300_000, 1500, 5000)
    assert not thermal_via_aspect_satisfied(299_999, 1500, 5000)
    assert not thermal_via_aspect_satisfied(None, 1500, 5000)
    observed = snapshot()
    nets = {("u1", "1"): "PGND"}
    limit = ThermalViaAspectLimit(drill_depth_um=1500, maximum_ratio_milli=5000)
    req = requirement().model_copy(update={"via_aspect_limit": limit})
    control = evaluate_pcb_thermal_via_requirement(req, observed, nets)
    assert control.status == "COMPLETE"
    stricter = req.model_copy(
        update={"via_aspect_limit": limit.model_copy(update={"maximum_ratio_milli": 4999})}
    )
    fault = evaluate_pcb_thermal_via_requirement(stricter, observed, nets)
    assert fault.status == "INCOMPLETE"
    assert all(v.disposition == "VIA_ASPECT_RATIO_EXCEEDED" for v in fault.vias)
    with pytest.raises(ValidationError, match="aspect ratio"):
        type(control).model_validate(
            {**control.model_dump(), "via_aspect_limit": stricter.via_aspect_limit}
        )
