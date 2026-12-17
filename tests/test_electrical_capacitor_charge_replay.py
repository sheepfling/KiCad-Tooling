"""Release replay retains the reviewed capacitor charge limit."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_capacitor_stored_charge import charge_limit
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_stored_charge_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = requirement(maximum_expected_voltage_v=10)
    entry = spec.requirements[0].model_copy(update={"stored_charge_limit": charge_limit()})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="stored-charge-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/stored-charge"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))
