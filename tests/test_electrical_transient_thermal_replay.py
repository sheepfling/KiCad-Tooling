"""Replay single-pulse thermal evidence from a retained electrical report."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_component_power_ratings import netlist, requirement
from tests.test_component_transient_thermal import thermal

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_transient_thermal_replay(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"transient_thermal": thermal()})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="transient-thermal-replay",
    )
    workspace.verify()
    ids = tuple(
        f"component-power-rating/sense-resistor/{name}"
        for name in ("transient-thermal-scope", "transient-thermal")
    )
    assert all(next(c for c in report.checks if c.id == key).status == "PASS" for key in ids)
    reject_omitted_electrical_checks(workspace, ids)
