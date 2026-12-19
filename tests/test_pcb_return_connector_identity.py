"""Connector reviews must agree with mapped PCB return identities."""

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.connector_electrical_metadata import (
    validate_connector_electrical_metadata,
)
from kicad_tooling.hwrepo.pcb_return_connector_identity import validate_return_connector_identities
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.test_pcb_return_schematic_identity import identity_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("conflict", ("none", "symbol", "footprint"))
def test_connector_review_agrees_with_return(conflict: str) -> None:
    returns = identity_spec()
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        interface_id="synthetic",
        pin_map={"1": "1"},
        basis="Synthetic",
        expected_symbol="Synthetic:Other" if conflict == "symbol" else "Synthetic:Port",
        expected_footprint="Synthetic:Other" if conflict == "footprint" else "Synthetic:Port",
    )
    if conflict == "none":
        validate_return_connector_identities(returns, (review,))
    else:
        with pytest.raises(ValueError, match="PCB return and connector review conflict"):
            validate_return_connector_identities(returns, (review,))


def test_connector_electrical_metadata_rejects_return_conflict() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J98.1",))), None, pcb_return_paths=identity_spec()
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        interface_id="synthetic",
        pin_map={"1": "1"},
        basis="Synthetic",
        expected_footprint="Synthetic:Other",
    )
    with pytest.raises(ValueError, match="PCB return and connector review conflict"):
        validate_connector_electrical_metadata(contract, (review,))


def test_unspecified_later_endpoint_preserves_declared_symbol() -> None:
    data = identity_spec().model_dump()
    endpoints = data["domains"][0]["endpoints"]
    endpoints[1].update(pad="J1.3", schematic_pin="J1.4", schematic_identity=None)
    returns = PcbReturnPathsAnalysis.model_validate(data)
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        interface_id="synthetic",
        pin_map={"1": "1"},
        basis="Synthetic",
        expected_symbol="Synthetic:Other",
    )
    with pytest.raises(ValueError, match="PCB return and connector review conflict"):
        validate_return_connector_identities(returns, (review,))
