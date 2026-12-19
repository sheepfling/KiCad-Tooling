"""Retained contact thermal and pulse checks cannot be omitted."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, native_netlist_xml, requirement
from tests.test_connector_contact_repetition import repetition_limit
from tests.test_connector_contact_thermal import thermal_limit

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.template_checkout,
]


def test_contact_thermal_evidence_replays_all_checks(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    item = contact().model_copy(
        update={
            "loss_limit": _limit(),
            "thermal_limit": thermal_limit(),
            "pulse_limit": pulse_limit(),
            "repetition_limit": repetition_limit(),
        }
    )
    result = electrical_evidence_workspace.run_native_requirement(
        contract_field="connector_contact_ratings",
        requirement=requirement(contacts=(item,)),
        netlist_xml=native_netlist_xml(),
        output_name="connector-thermal-replay",
    )
    prefix = "connector-contact-rating/host-connector/contact-vbus-contact"
    checks = {row.id: row.status for row in result.checks}
    assert checks[f"{prefix}/temperature"] == "PASS"
    assert checks[f"{prefix}/repetition/rms"] == "PASS"
    electrical_evidence_workspace.verify()
    reject_omitted_electrical_checks(
        electrical_evidence_workspace,
        (f"{prefix}/temperature", f"{prefix}/repetition/rms", f"{prefix}/pulse/i2t"),
    )
