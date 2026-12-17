"""Replay the source-bound fuse bypass screen."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_bypass import bypass_netlist, bypass_screen
from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_fuse_bypass_is_replayed(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    rating = fuse_rating().model_copy(update={"bypass": bypass_screen(1)})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(bypass_netlist()),
        output_name="fuse-bypass-replay",
    )
    workspace.verify()
    check_id = "component-power-rating/input-fuse/fuse-resistive-bypass"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_parallel_fuse_bypass_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen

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
    rating = fuse_rating().model_copy(
        update={
            "bypass": FuseBypassScreen(
                maximum_resistance_ohm=0.5,
                basis="Synthetic",
                include_parallel_direct=True,
            )
        }
    )
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(observed),
        output_name="parallel-fuse-replay",
        expected_status="FAIL",
    )
    check_id = "component-power-rating/input-fuse/fuse-resistive-bypass"
    assert next(item for item in report.checks if item.id == check_id).status == "FAIL"
    with pytest.raises(ValueError, match="did not pass"):
        workspace.verify()

    from kicad_tooling.hwrepo.contracts import write_model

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
