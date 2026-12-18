"""Power and pin-relationship contracts reconcile native pin signatures."""

import pytest

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerPinSignatureRequirement
from kicad_tooling.hwrepo.power_relationship_signatures import (
    validate_power_relationship_signatures,
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("conflict", [False, True])
def test_power_and_relationship_signature_consistency(conflict: bool) -> None:
    power = power_connectivity_requirement()
    rail = power.rails[0]
    load = rail.loads[0]
    endpoint = load.endpoints[0].model_copy(
        update={
            "pin_signatures": (PowerPinSignatureRequirement(pin="U40.1", function="VIN"),),
        }
    )
    power = power.model_copy(
        update={
            "rails": (
                rail.model_copy(
                    update={
                        "loads": (
                            load.model_copy(update={"endpoints": (endpoint, *load.endpoints[1:])}),
                        ),
                    }
                ),
            )
        }
    )
    relationships = PinConnectivityAnalysis(
        basis="Synthetic reviewed relationships",
        rules=(
            PinRelationshipRule(
                id="input",
                basis="Synthetic input",
                topology="assigned",
                pins=("U40.1",),
                expected_pin_functions={"U40.1": "VOUT" if conflict else "VIN"},
            ),
        ),
    )
    if conflict:
        with pytest.raises(ValueError, match="conflict on U40.1 function"):
            validate_power_relationship_signatures(power, relationships)
    else:
        validate_power_relationship_signatures(power, relationships)


@pytest.mark.parametrize("conflict", [False, True])
def test_power_and_connector_signature_consistency(conflict: bool) -> None:
    from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
    from kicad_tooling.hwrepo.power_connector_identity import validate_power_connector_identities

    power = power_connectivity_requirement()
    rail = power.rails[0]
    group = rail.source_groups[0]
    endpoint = group.endpoints[0].model_copy(
        update={
            "pin_signatures": (PowerPinSignatureRequirement(pin="J40.1", function="VIN"),),
        }
    )
    group = group.model_copy(update={"endpoints": (endpoint, *group.endpoints[1:])})
    power = power.model_copy(
        update={"rails": (rail.model_copy(update={"source_groups": (group,)}),)}
    )
    review = ConnectorInterfaceReview(
        reference="J40",
        disposition="interface",
        basis="Synthetic connector",
        interface_id="input",
        pin_map={"1": "1"},
        expected_pin_functions={"1": "VOUT" if conflict else "VIN"},
    )
    if conflict:
        with pytest.raises(ValueError, match="conflict on J40.1 function"):
            validate_power_connector_identities(power, (review,))
    else:
        validate_power_connector_identities(power, (review,))


def test_shared_power_function_case_conflict() -> None:
    from kicad_tooling.hwrepo.power_signature_inventory import validate_power_signature_inventory

    with pytest.raises(ValueError, match="conflict on U1.1 function"):
        validate_power_signature_inventory((("U1.1", "VIN", None), ("U1.1", "vin", None)))
