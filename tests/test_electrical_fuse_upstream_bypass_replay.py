"""Replay upstream fuse bypass evidence."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_bypass import bypass_screen
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity
from tests.test_fuse_upstream_bypass import upstream_bypass_netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_upstream_bypass_is_replayed(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    rating = fuse_rating().model_copy(
        update={"selectivity": selectivity(), "bypass": bypass_screen()}
    )
    observed = upstream_bypass_netlist().model_copy(update={"dnp_components": ("R1",)})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(observed),
        output_name="upstream-bypass-replay",
    )
    workspace.verify()
    check_id = "component-power-rating/input-fuse/upstream-fuse-resistive-bypass"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))
