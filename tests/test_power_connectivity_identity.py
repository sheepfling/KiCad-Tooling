"""Shared direct power components must have consistent identities."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("conflict", [False, True])
def test_shared_component_identity_across_rails(conflict: bool) -> None:
    spec = power_connectivity_requirement()
    rail = spec.rails[0]
    endpoint = rail.loads[0].endpoints[0]
    other = endpoint.model_copy(
        update={
            "pins": ("U40.2",),
            "footprint": "Synthetic:Other" if conflict else endpoint.footprint,
        }
    )
    load = rail.loads[0].model_copy(update={"endpoints": (other,)})
    second = rail.model_copy(
        update={
            "id": "second",
            "net": "VOUT",
            "source_groups": (
                rail.source_groups[0].model_copy(
                    update={
                        "endpoints": (
                            rail.source_groups[0]
                            .endpoints[0]
                            .model_copy(
                                update={
                                    "reference": "J42",
                                    "pins": ("J42.1",),
                                }
                            ),
                        )
                    }
                ),
            ),
            "loads": (load,),
        }
    )
    data = {**spec.model_dump(), "rails": (rail, second)}
    if conflict:
        with pytest.raises(ValidationError, match="conflict on U40"):
            PowerConnectivityAnalysis.model_validate(data)
    else:
        assert len(PowerConnectivityAnalysis.model_validate(data).rails) == 2
