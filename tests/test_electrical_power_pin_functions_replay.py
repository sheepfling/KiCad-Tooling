"""Replay reviewed power terminal-function evidence."""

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

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_power_pin_function_replay(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = requirement()
    entry = spec.requirements[0].model_copy(
        update={
            "expected_pin_functions": ("A", "B"),
            "expected_pin_electrical_types": ("passive", "passive"),
        }
    )
    observed = netlist().model_copy(
        update={
            "pin_functions": {"R1.1": "A", "R1.2": "B"},
            "pin_electrical_types": {"R1.1": "passive", "R1.2": "passive"},
        }
    )
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(observed),
        output_name="power-pin-function-replay",
    )
    workspace.verify()
    check_id = "component-power-rating/sense-resistor/pin-1-function"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(
        workspace, (check_id, "component-power-rating/sense-resistor/pin-1-electrical-type")
    )
