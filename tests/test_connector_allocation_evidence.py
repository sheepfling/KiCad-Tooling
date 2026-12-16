"""Retained evidence must reproduce the reviewed parallel allocation."""

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_connector_contact_ratings import netlist, requirement
from tests.test_connector_current_allocations import allocation
from tests.test_connector_open_contact_checks import scenario
from tests.test_connector_parallel_current import _requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_parallel_allocation_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    entry = _requirement(1.4)
    limit = entry.current_groups[0].model_copy(
        update={
            "parallel_allocation": allocation(0.7, 0.7),
            "open_contact_scenarios": (scenario("a", "b", 0.8),),
        }
    )
    second = entry.contacts[1].model_copy(update={"expected_function": "GND"})
    entry = entry.model_copy(
        update={"current_groups": (limit,), "contacts": (entry.contacts[0], second)}
    )
    spec = requirement().model_copy(update={"requirements": (entry,)})
    observed = netlist().model_copy(update={"nets": {"VBUS": ("J1.1", "J1.2")}})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="connector_contact_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="connector-allocation-replay",
    )
    workspace.verify()
    check_id = "connector-contact-rating/host-connector/group-bank/parallel-allocation"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    open_id = "connector-contact-rating/host-connector/group-bank/open-a"
    assert next(check for check in report.checks if check.id == open_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id, open_id))
    retained = read_model(workspace.path, ElectricalAnalysisReport)
    changed = tuple(
        check.model_copy(update={"detail": "Altered allocation evidence"})
        if check.id == check_id
        else check
        for check in retained.checks
    )
    write_model(workspace.path, retained.model_copy(update={"checks": changed}))
    with pytest.raises(ValueError, match="checks fail or omit"):
        workspace.verify()
