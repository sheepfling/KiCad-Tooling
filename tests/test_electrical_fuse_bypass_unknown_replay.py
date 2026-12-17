"""Incomplete bypass evidence cannot authorize retained electrical results."""

import pytest

from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_bypass import bypass_netlist, bypass_screen
from tests.test_fuse_bypass_unknown import unknown_resistor
from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_unknown_bypass_cannot_be_verified(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
):
    workspace = electrical_evidence_workspace
    rating = fuse_rating().model_copy(update={"bypass": bypass_screen(2)})
    observed = unknown_resistor(bypass_netlist(), "R1")
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(observed),
        output_name="unknown-fuse-bypass",
        expected_status="FAIL",
    )
    check_id = "component-power-rating/input-fuse/fuse-resistive-bypass"
    assert report.status == "FAIL"
    assert next(c for c in report.checks if c.id == check_id).status == "NOT_RUN"
    with pytest.raises(ValueError, match="did not pass"):
        workspace.verify()

    from kicad_tooling.hwrepo.contracts import write_model

    falsified = report.model_copy(
        update={
            "status": "PASS",
            "checks": tuple(
                check.model_copy(update={"status": "PASS"}) if check.id == check_id else check
                for check in report.checks
            ),
        }
    )
    write_model(workspace.path, falsified)
    with pytest.raises(ValueError, match="checks fail or omit"):
        workspace.verify()
