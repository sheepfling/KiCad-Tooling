"""Retained electrical evidence includes cross-contract fuse consistency."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity, selectivity_netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_selectivity_clearing_replays(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    rating = fuse_rating().model_copy(
        update={
            "clearing": clearing(),
            "selectivity": selectivity().model_copy(
                update={"maximum_downstream_total_a2s": 20, "minimum_upstream_pre_arcing_a2s": 21}
            ),
        }
    )
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(selectivity_netlist()),
        output_name="selectivity-clearing-replay",
    )
    workspace.verify()
    check_id = "component-power-rating/input-fuse/fuse-selectivity-clearing-consistency"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))
