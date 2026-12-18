"""Mapped series paths agree with reviewed connector pin metadata."""

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.power_path_connector_consistency import (
    validate_power_path_connector_consistency,
)
from tests.design_lint_fixtures.power_paths import power_path_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.connector_lint]


@pytest.mark.parametrize("conflict", [False, True])
def test_path_connector_signature_consistency(conflict: bool) -> None:
    mapping = power_path_map()
    path = mapping.paths[0]
    start = path.start.model_copy(
        update={
            "part_id": "SYNTHETIC",
            "pin_function": "VIN",
            "pin_electrical_type": "passive",
        }
    )
    mapping = mapping.model_copy(update={"paths": (path.model_copy(update={"start": start}),)})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic input",
        interface_id="input",
        pin_map={"1": "1"},
        expected_pin_functions={"1": "VOUT" if conflict else "VIN"},
    )
    if conflict:
        with pytest.raises(ValueError, match="conflict on J1.1 function"):
            validate_power_path_connector_consistency(mapping, (review,))
    else:
        validate_power_path_connector_consistency(mapping, (review,))
