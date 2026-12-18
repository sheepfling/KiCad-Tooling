"""Replay connector loaded-contact coverage and current checks."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_connector_contact_ratings import netlist
from tests.test_connector_loaded_contacts import configured, population

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_loaded_contact_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="connector_contact_ratings",
        requirement=configured(population()),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="loaded-contact-replay",
    )
    workspace.verify()
    ids = tuple(
        f"connector-contact-rating/host-connector/loaded-operating/{suffix}"
        for suffix in ("coverage", "current")
    )
    assert all(next(c for c in report.checks if c.id == id_).status == "PASS" for id_ in ids)
    reject_omitted_electrical_checks(workspace, ids)
