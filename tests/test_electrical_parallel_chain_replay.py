"""Verify that release replay preserves a bounded parallel bypass failure."""

import pytest

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_bypass import bypass_netlist
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_resistor_parallel_chains import branch_netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_parallel_chain_failure_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    fuse = bypass_netlist()
    branches = branch_netlist()
    observed = fuse.model_copy(
        update={
            "components": {**fuse.components, **branches.components},
            "component_symbols": {**fuse.component_symbols, **branches.component_symbols},
            "component_pin_numbers": {
                **fuse.component_pin_numbers,
                **branches.component_pin_numbers,
            },
            "nets": {
                "VIN": ("F1.1", "R1.1", "R3.1"),
                "FUSED": ("F1.2", "R2.2", "R4.2"),
                "X": branches.nets["X"],
                "Y": branches.nets["Y"],
            },
        }
    )
    rating = fuse_rating().model_copy(
        update={
            "bypass": FuseBypassScreen(
                maximum_parts=2,
                maximum_resistance_ohm=1,
                basis="Synthetic",
                include_parallel_chains=True,
            )
        }
    )
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(observed),
        output_name="parallel-chain-replay",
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
