"""Direct rail and connector review identities must agree."""

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.power_connector_identity import validate_power_connector_identities
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.connector_lint]


@pytest.mark.parametrize("conflict", ["symbol", "footprint", "none", "unspecified"])
def test_direct_power_connector_identity(conflict: str) -> None:
    review = ConnectorInterfaceReview(
        reference="J40",
        disposition="interface",
        basis="Synthetic connector",
        interface_id="input",
        pin_map={"1": "1"},
        expected_symbol="Synthetic:Other"
        if conflict == "symbol"
        else None
        if conflict == "unspecified"
        else "Synthetic:PowerInput",
        expected_footprint="Synthetic:Other"
        if conflict == "footprint"
        else None
        if conflict == "unspecified"
        else "Connector_BarrelJack:BarrelJack_Horizontal",
    )
    if conflict in {"symbol", "footprint"}:
        with pytest.raises(ValueError, match=f"conflict on J40 {conflict}"):
            validate_power_connector_identities(power_connectivity_requirement(), (review,))
    else:
        validate_power_connector_identities(power_connectivity_requirement(), (review,))
