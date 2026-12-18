"""Series paths and direct rails must agree on shared component identities."""

import pytest

from kicad_tooling.hwrepo.power_path_rail_identity import validate_power_path_rail_identities
from tests.design_lint_fixtures.power_paths import power_path_map
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("conflict", [False, True])
def test_series_and_direct_rail_component_identity(conflict: bool) -> None:
    paths = power_path_map()
    rails = power_connectivity_requirement()
    rail = rails.rails[0]
    endpoint = (
        rail.loads[0]
        .endpoints[0]
        .model_copy(
            update={
                "reference": "FB1",
                "pins": ("FB1.2",),
                "symbol": "Device:FerriteBead",
                "footprint": "Synthetic:Other" if conflict else "Synthetic:0603",
            }
        )
    )
    load = rail.loads[0].model_copy(update={"endpoints": (endpoint,)})
    rails = rails.model_copy(update={"rails": (rail.model_copy(update={"loads": (load,)}),)})
    if conflict:
        with pytest.raises(ValueError, match="conflict on FB1"):
            validate_power_path_rail_identities(paths, rails)
    else:
        validate_power_path_rail_identities(paths, rails)
