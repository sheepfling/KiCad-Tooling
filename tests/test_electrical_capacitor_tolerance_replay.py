"""Replay the native nominal and effective capacitor tolerance check."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_capacitor_series_sharing import series_netlist
from tests.test_electrical_capacitor_tolerance import tolerance_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_tolerance_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    observed = series_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "C1": observed.components["C1"].model_copy(update={"value": "1.5uF"}),
            }
        }
    )
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=tolerance_spec(),
        netlist_xml=contract_netlist_xml(observed),
        output_name="capacitor-tolerance-replay",
    )
    workspace.verify()
    id_ = "capacitor-series/stack/upper/nominal-capacitance"
    assert next(c for c in report.checks if c.id == id_).status == "PASS"
    reject_omitted_electrical_checks(workspace, (id_,))
