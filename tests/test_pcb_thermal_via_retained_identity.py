"""Require complete thermal-via reports to retain fitted pad identity."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from tests.pcb_thermal_via_support import (
    NETLIST_SHA256,
    netlist,
    snapshot,
    source_evidence,
    thermal_map,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage"),
]


@pytest.mark.parametrize(
    "changes",
    (
        {"observed_net": "OTHER"},
        {"observed_footprint": "Synthetic:Other"},
        {"dnp": True},
        {"dnp": None},
        {"pad_position_nm": None},
    ),
)
def test_complete_thermal_via_entry_requires_matching_fitted_pad(changes) -> None:
    report = pcb_thermal_via_coverage(
        thermal_map(),
        evidence=source_evidence(snapshot()),
        netlist_sha256=NETLIST_SHA256,
        netlist=netlist(),
        mode="review",
    )
    entry = report.entries[0]
    assert entry.status == "COMPLETE"
    with pytest.raises(ValidationError):
        type(entry).model_validate({**entry.model_dump(), **changes})
