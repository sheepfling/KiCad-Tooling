"""Test-access targets must agree with reviewed PCB return identities."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.test_access_support import routed_access_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("conflict", ("none", "symbol", "footprint"))
def test_access_copper_target_agrees_with_return(conflict: str) -> None:
    access = routed_access_requirement()
    decision = access.decisions[0]
    assert decision.mode == "required"
    target = decision.endpoints[0].copper_target
    assert target is not None
    returns = PcbReturnPathsAnalysis(
        basis="Synthetic",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic",
                topology="direct",
                endpoints=(
                    PcbReturnEndpointRequirement(
                        pad=target.pin,
                        schematic_pin=target.pin,
                        net=decision.net,
                        footprint="Synthetic:Other"
                        if conflict == "footprint"
                        else target.footprint,
                        schematic_identity=PcbReturnSchematicIdentity(
                            symbol="Synthetic:Other" if conflict == "symbol" else target.symbol,
                            part_id="SYNTHETIC",
                            basis="Synthetic",
                        ),
                    ),
                    PcbReturnEndpointRequirement(
                        pad="J99.1",
                        schematic_pin="J99.1",
                        net=decision.net,
                        footprint="Synthetic:Port",
                    ),
                ),
            ),
        ),
    )

    def build() -> None:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J98.1",))),
            None,
            test_access=access,
            pcb_return_paths=returns,
        )

    if conflict == "none":
        build()
    else:
        with pytest.raises(ValidationError, match="Test access and PCB return conflict"):
            build()
