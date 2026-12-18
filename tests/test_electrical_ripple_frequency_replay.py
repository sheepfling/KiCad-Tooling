"""Replay required capacitor ripple frequency coverage."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_capacitor_ripple_frequency_coverage import frequency_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_frequency_coverage_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=frequency_spec((100, 1000)),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="ripple-frequency-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/ripple-frequency-coverage"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))
