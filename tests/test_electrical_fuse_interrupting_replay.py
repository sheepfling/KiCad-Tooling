"""Retain source-bound fuse interrupting evidence."""

import pytest

from kicad_tooling.hwrepo.fuse_interrupting_models import (
    FuseDcFaultCurrentBasis,
    FuseDcTimeConstantScope,
)
from kicad_tooling.hwrepo.fuse_startup_models import FuseStartupCurrentEnvelope
from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.slow,
]


def test_fuse_interrupting_is_replayed(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    rating = fuse_rating().model_copy(
        update={
            "dc_time_constant": FuseDcTimeConstantScope(
                maximum_circuit_time_constant_s=0.005,
                rated_maximum_time_constant_s=0.005,
                basis="Synthetic reviewed DC time constant",
            )
        }
    )
    rating = rating.model_copy(
        update={
            "dc_fault_current_basis": FuseDcFaultCurrentBasis(
                maximum_source_voltage_v=24,
                minimum_fault_loop_resistance_ohm=0.048,
                basis="Synthetic resistive DC source",
            ),
            "startup": startup().model_copy(
                update={
                    "current_envelope": FuseStartupCurrentEnvelope(
                        maximum_current_a=30,
                        maximum_duration_s=0.01,
                        basis="Synthetic startup current",
                    )
                }
            ),
        }
    )
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=fuse_spec(rating),
        netlist_xml=contract_netlist_xml(fuse_netlist()),
        output_name="fuse-interrupting-replay",
    )
    workspace.verify()
    check_id = "component-power-rating/input-fuse/fuse-interrupting-current"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    time_id = "component-power-rating/input-fuse/fuse-dc-time-constant"
    assert next(c for c in report.checks if c.id == time_id).status == "PASS"
    startup_id = "component-power-rating/input-fuse/fuse-startup-envelope"
    assert next(c for c in report.checks if c.id == startup_id).status == "PASS"
    fault_id = "component-power-rating/input-fuse/fuse-dc-fault-current-bound"
    assert next(c for c in report.checks if c.id == fault_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id, time_id, startup_id, fault_id))
