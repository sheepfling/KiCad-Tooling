"""Replay a parallel capacitor discharge bypass through release evidence."""

import pytest

from kicad_tooling.hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from kicad_tooling.hwrepo.contracts import write_model
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_capacitor_discharge_path import discharge_resistor
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_capacitor_parallel_bypass import parallel_fixture
from tests.test_component_voltage_ratings import requirement as voltage_requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_parallel_discharge_bypass_cannot_authorize_release(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = voltage_requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "bypass": CapacitorResistiveBypass(
                maximum_resistance_ohm=1, basis="Synthetic", include_parallel_direct=True
            ),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(parallel_fixture()),
        output_name="parallel-discharge-replay",
        expected_status="FAIL",
    )
    check_id = "component-voltage-rating/input-capacitor/discharge-bypass"
    assert next(check for check in report.checks if check.id == check_id).status == "FAIL"
    with pytest.raises(ValueError, match="did not pass"):
        workspace.verify()
    falsified = report.model_copy(
        update={
            "status": "PASS",
            "checks": tuple(
                check.model_copy(update={"status": "PASS"}) if check.id == check_id else check
                for check in report.checks
            ),
        }
    )
    write_model(workspace.path, falsified)
    with pytest.raises(ValueError, match="checks fail or omit"):
        workspace.verify()
