"""Reconcile test-access identities with independently authored reviews."""

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.connector_electrical_metadata import (
    validate_connector_electrical_metadata,
)
from kicad_tooling.hwrepo.power_path_electrical_consistency import (
    validate_power_path_electrical_consistency,
)
from tests.design_lint_fixtures.power_paths import power_path_map
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.test_access_support import routed_access_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def test_connector_review_checks_target_identity() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))), None, test_access=routed_access_requirement()
    )
    review = ConnectorInterfaceReview(
        reference="U1",
        disposition="interface",
        interface_id="synthetic-interface",
        pin_map={"1": "1"},
        basis="Synthetic identity review",
        expected_symbol="Synthetic:Other",
    )
    with pytest.raises(ValueError, match="connector review conflict on u1"):
        validate_connector_electrical_metadata(contract, (review,))
    validate_connector_electrical_metadata(
        contract, (review.model_copy(update={"expected_symbol": "Synthetic:Controller"}),)
    )


def test_power_path_checks_target_identity() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))), None, test_access=routed_access_requirement()
    )
    mapping = power_path_map()
    path = mapping.paths[0]
    # Keep the connector identity compatible so the target is the conflict.
    access = contract.test_access
    assert access is not None and access.mode == "required"
    decision = access.decisions[0]
    assert decision.mode == "required"
    endpoint = decision.endpoints[0].model_copy(
        update={"symbol": path.start.symbol, "footprint": path.start.footprint}
    )
    access = access.model_copy(
        update={"decisions": (decision.model_copy(update={"endpoints": (endpoint,)}),)}
    )
    contract = contract.model_copy(update={"test_access": access})
    with pytest.raises(ValueError, match="power path conflict on u1"):
        validate_power_path_electrical_consistency(mapping, contract)


def test_direct_power_checks_target_identity() -> None:
    from kicad_tooling.hwrepo.test_access_identity import validate_access_power_identities
    from tests.electrical_power_connectivity_support import power_connectivity_requirement

    access = routed_access_requirement()
    power = power_connectivity_requirement()
    rail = power.rails[0]
    load = rail.loads[0]
    endpoint = load.endpoints[0]
    changed = endpoint.model_copy(update={"reference": "U1", "symbol": "Synthetic:Other"})
    load = load.model_copy(update={"endpoints": (changed,)})
    power = power.model_copy(update={"rails": (rail.model_copy(update={"loads": (load,)}),)})
    with pytest.raises(ValueError, match="direct power conflict on u1"):
        validate_access_power_identities(access.decisions, power)
