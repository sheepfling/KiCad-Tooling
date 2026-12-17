"""Release replay rejects relabeled resistor working-voltage reviews."""

import pytest

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_bypass import bypass_netlist
from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_voltage_review_cannot_authorize_release(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    observed = bypass_netlist()
    observed = observed.model_copy(
        update={
            "nets": {"VIN": ("F1.1", "R1.1"), "MID": ("R1.2", "R2.1"), "FUSED": ("F1.2", "R2.2")}
        }
    )
    screen = FuseBypassScreen(
        maximum_parts=2,
        maximum_resistance_ohm=0.01,
        basis="Synthetic",
        include_parallel_chains=True,
        maximum_terminal_voltage_v=24,
        terminal_voltage_basis="Synthetic DC envelope",
        resistor_tolerances=tuple(
            ResistorTolerance(
                reference=ref,
                fraction=0.1,
                basis="Synthetic",
                allowable_voltage_v=1,
                voltage_basis="Synthetic working rating",
            )
            for ref in ("R1", "R2")
        ),
    )
    workspace = electrical_evidence_workspace
    spec = fuse_spec(fuse_rating().model_copy(update={"bypass": screen}))
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="parallel-voltage-replay",
        expected_status="FAIL",
    )
    check_id = "component-power-rating/input-fuse/fuse-resistive-bypass"
    check = next(item for item in report.checks if item.id == check_id)
    assert check.status == "NOT_RUN"
    assert "voltage bounds" in check.detail
    with pytest.raises(ValueError, match="did not pass"):
        workspace.verify()
    falsified = report.model_copy(
        update={
            "status": "PASS",
            "checks": tuple(
                item.model_copy(update={"status": "PASS"}) if item.id == check_id else item
                for item in report.checks
            ),
        }
    )
    write_model(workspace.path, falsified)
    with pytest.raises(ValueError, match="checks fail or omit"):
        workspace.verify()
