"""Direct power signatures agree with component rating contracts."""

import pytest

from kicad_tooling.hwrepo.electrical_rating_metadata_consistency import (
    validate_rating_metadata_consistency,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerPinSignatureRequirement
from tests.electrical_power_connectivity_support import power_connectivity_requirement
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.component_lint]


@pytest.mark.parametrize("conflict", [False, True])
def test_direct_power_and_rating_signatures(conflict: bool) -> None:
    power = power_connectivity_requirement()
    rail = power.rails[0]
    load = rail.loads[0]
    endpoint = load.endpoints[0].model_copy(
        update={
            "reference": "C1",
            "symbol": "Device:C",
            "footprint": "Capacitor_SMD:C_0603_1608Metric",
            "pins": ("C1.1",),
            "pin_signatures": (PowerPinSignatureRequirement(pin="C1.1", function="1"),),
        }
    )
    power = power.model_copy(
        update={
            "rails": (
                rail.model_copy(
                    update={
                        "loads": (load.model_copy(update={"endpoints": (endpoint,)}),),
                    }
                ),
            )
        }
    )
    rating = requirement()
    rating = rating.model_copy(
        update={
            "requirements": (
                rating.requirements[0].model_copy(
                    update={
                        "expected_pin_functions": ("2" if conflict else "1", "2"),
                    }
                ),
            )
        }
    )
    if conflict:
        with pytest.raises(ValueError, match="Conflicting reviewed function"):
            validate_rating_metadata_consistency(rating, None, None, power_connectivity=power)
    else:
        validate_rating_metadata_consistency(rating, None, None, power_connectivity=power)


@pytest.mark.parametrize("conflict", [False, True])
def test_series_power_and_rating_signatures(conflict: bool) -> None:
    from kicad_tooling.hwrepo.power_path_models import PowerPathMap
    from tests.design_lint_fixtures.power_paths import power_path_map

    paths = power_path_map()
    path = paths.paths[0]
    element = path.elements[0].model_copy(
        update={
            "reference": "C1",
            "symbol": "Device:C",
            "footprint": "Capacitor_SMD:C_0603_1608Metric",
            "part_id": "CAP-0603-16V",
            "side_a_pin": "C1.1",
            "side_b_pin": "C1.2",
            "side_a_function": "1",
        }
    )
    mapping = PowerPathMap(
        basis=paths.basis, paths=(path.model_copy(update={"elements": (element,)}),)
    )
    rating = requirement()
    rating = rating.model_copy(
        update={
            "requirements": (
                rating.requirements[0].model_copy(
                    update={
                        "expected_pin_functions": ("2" if conflict else "1", "2"),
                    }
                ),
            )
        }
    )
    if conflict:
        with pytest.raises(ValueError, match="Conflicting reviewed function"):
            validate_rating_metadata_consistency(rating, None, None, power_paths=mapping)
    else:
        validate_rating_metadata_consistency(rating, None, None, power_paths=mapping)
