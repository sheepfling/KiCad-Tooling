"""Direct power endpoints require exact component pin references."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_connectivity_models import PowerPinEndpointRequirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("pin", ["U40", "U40.1.extra", "U41.1"])
def test_invalid_direct_power_pin_reference(pin: str) -> None:
    with pytest.raises(ValidationError, match="exact pins of the declared component"):
        PowerPinEndpointRequirement(
            id="input",
            reference="U40",
            symbol="Synthetic:Input",
            footprint="Synthetic:QFN",
            pins=(pin,),
        )


def test_named_and_numeric_pins_are_valid() -> None:
    endpoint = PowerPinEndpointRequirement(
        id="input",
        reference="U40",
        symbol="Synthetic:Input",
        footprint="Synthetic:QFN",
        pins=("U40.1", "U40.A1"),
    )
    assert endpoint.pins == ("U40.1", "U40.A1")
