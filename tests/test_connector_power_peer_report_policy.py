"""Serialized connector reports preserve valid power policy boundaries."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageEntry

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "policy",
    (
        {"require_external_power_peer": False, "required_power_peer_pins": {"3": ("U1.1",)}},
        {"require_external_power_peer": True, "required_power_peer_pins": {"4": ("U1.1",)}},
        {"require_external_power_peer": True, "required_power_peer_pins": {"3": ("J1.3",)}},
        {"require_all_power_peer_pins": True},
    ),
)
def test_report_rejects_invalid_power_policies(policy: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ConnectorCoverageEntry.model_validate(
            {
                "reference": "J1",
                "status": "COVERED",
                "interface_pin_map": {"3": "3"},
                **policy,
            }
        )


def test_not_applicable_report_cannot_request_power_checks() -> None:
    with pytest.raises(ValidationError):
        ConnectorCoverageEntry(
            reference="J1", status="NOT_APPLICABLE", require_connected_power_roles=True
        )
