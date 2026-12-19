"""Retained connector fuse coordination is replayed from native evidence."""

import pytest

from tests.connector_fuse_parity_support import coordinated_netlist_xml
from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.test_connector_contact_ratings import contact, requirement
from tests.test_connector_fuse_withstand import fuse_requirements, withstand

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.template_checkout,
]


def test_connector_fuse_evidence_replays(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
):
    item = contact(expected_net="FUSED").model_copy(update={"fuse_withstand": withstand()})
    result = electrical_evidence_workspace.run_native_requirement(
        contract_field="connector_contact_ratings",
        requirement=requirement(contacts=(item,)),
        additional_contract={"component_power_ratings": fuse_requirements()},
        netlist_xml=coordinated_netlist_xml(),
        output_name="connector-fuse-replay",
    )
    check_id = "connector-contact-rating/host-connector/contact-vbus-contact/fuse-withstand"
    assert next(row for row in result.checks if row.id == check_id).status == "PASS"
    electrical_evidence_workspace.verify()
    reject_omitted_electrical_checks(electrical_evidence_workspace, (check_id,))
