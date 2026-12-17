"""Release replay retains individually reviewed resistor tolerance evidence."""

import pytest

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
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


def test_tolerance_failure_cannot_authorize_release(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    observed = bypass_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": "0.8"}),
                "R2": observed.components["R2"].model_copy(update={"value": "0.8"}),
            },
            "nets": {"VIN": ("F1.1", "R1.1", "R2.1"), "FUSED": ("F1.2", "R1.2", "R2.2")},
        }
    )
    screen = FuseBypassScreen(
        maximum_parts=2,
        maximum_resistance_ohm=0.38,
        basis="Synthetic",
        include_parallel_chains=True,
        resistor_tolerances=tuple(
            ResistorTolerance(reference=ref, fraction=0.1, basis="Synthetic")
            for ref in ("R1", "R2")
        ),
    )
    rating = fuse_rating().model_copy(update={"bypass": screen})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(observed),
        output_name="parallel-tolerance-replay",
        expected_status="FAIL",
    )
    check_id = "component-power-rating/input-fuse/fuse-resistive-bypass"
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
