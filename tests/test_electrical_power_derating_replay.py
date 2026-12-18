"""Retained electrical evidence replays the reviewed derating check."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_component_power_derating import curve
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_power_derating_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace) -> None:
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"power_derating": curve(75)})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="power-derating-replay",
    )
    workspace.verify()
    check_id = "component-power-rating/sense-resistor/derating-power"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))
