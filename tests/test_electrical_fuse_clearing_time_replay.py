"""Replay fuse clearing-time evidence."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_clearing_time import clearing_time
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_clearing_time_is_replayed(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    rating = fuse_rating().model_copy(update={"clearing_time": clearing_time()})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(fuse_netlist()),
        output_name="fuse-clearing-time-replay",
    )
    workspace.verify()
    check_id = "component-power-rating/input-fuse/fuse-clearing-time"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))
