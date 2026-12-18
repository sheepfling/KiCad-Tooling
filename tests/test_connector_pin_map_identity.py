"""Connector pin maps must preserve unique native contact identities."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageEntry
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize(
    "pin_map", ({"A": "1", "a": "2"}, {"1": "A", "2": "a"}, {"1": "A", "2": "A"})
)
def test_case_ambiguous_pin_maps_are_rejected(pin_map: dict[str, str]) -> None:
    with pytest.raises(ValidationError, match="pin numbers must be unique"):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic review",
            interface_id="test",
            pin_map=pin_map,
        )
    with pytest.raises(ValidationError, match="pin numbers must be unique"):
        ConnectorCoverageEntry(reference="J1", status="COVERED", interface_pin_map=pin_map)


def test_distinct_alphanumeric_pin_map_is_valid() -> None:
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic review",
        interface_id="test",
        pin_map={"A1": "B1", "A2": "B2"},
    )
    assert len(review.pin_map) == 2
