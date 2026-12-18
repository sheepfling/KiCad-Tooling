"""Require retained piecewise fuse checks during source-bound replay."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_clearing_time_curve import time_curve
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity_netlist
from tests.test_fuse_selectivity_curves import _spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


@pytest.mark.parametrize("kind", ("time", "selectivity"))
def test_piecewise_checks_cannot_be_omitted(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace, kind: str
) -> None:
    if kind == "time":
        rating = fuse_rating().model_copy(update={"clearing_time": time_curve(((100, 500, 0.1),))})
        observed = fuse_netlist()
        suffixes = ("fuse-clearing-time-curve-coverage", "fuse-clearing-time-curve-bound")
    else:
        spec = _spec(((100, 500, 8),), ((100, 500, 10),))
        spec = spec.model_copy(
            update={"minimum_upstream_pre_arcing_a2s": 10, "maximum_downstream_total_a2s": 8}
        )
        rating = fuse_rating().model_copy(update={"selectivity": spec})
        observed = selectivity_netlist()
        suffixes = (
            "fuse-selectivity-curve-coverage",
            "fuse-selectivity-curve-energy",
            "fuse-selectivity-curve-consistency",
        )
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(observed),
        output_name=f"fuse-piecewise-{kind}-replay",
    )
    workspace.verify()
    ids = tuple(f"component-power-rating/input-fuse/{suffix}" for suffix in suffixes)
    assert all(next(c for c in report.checks if c.id == id_).status == "PASS" for id_ in ids)
    reject_omitted_electrical_checks(workspace, ids)
