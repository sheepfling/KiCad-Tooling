"""PCB return and direct power contracts agree on shared component identities."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_power_identity import validate_return_power_identities
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("conflict", ("none", "symbol", "footprint"))
def test_shared_power_return_identity(conflict: str) -> None:
    power = power_connectivity_requirement()
    source = power.rails[0].source_groups[0].endpoints[0]
    returns = PcbReturnPathsAnalysis(
        basis="Synthetic",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic",
                topology="direct",
                endpoints=(
                    PcbReturnEndpointRequirement(
                        pad=f"{source.reference}.1",
                        schematic_pin=f"{source.reference}.1",
                        net=power.rails[0].net,
                        footprint="Synthetic:Other"
                        if conflict == "footprint"
                        else source.footprint,
                        schematic_identity=PcbReturnSchematicIdentity(
                            symbol="Synthetic:Other" if conflict == "symbol" else source.symbol,
                            part_id="SYNTHETIC",
                            basis="Synthetic",
                        ),
                    ),
                    PcbReturnEndpointRequirement(
                        pad="J99.1",
                        schematic_pin="J99.1",
                        net=power.rails[0].net,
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
            power,
            pcb_return_paths=returns,
        )

    if conflict == "none":
        build()
    else:
        with pytest.raises(ValidationError, match="PCB return and direct power conflict"):
            build()


@pytest.mark.parametrize("conflict", (False, True))
def test_bond_footprint_agrees_with_direct_power(conflict: bool) -> None:
    power = power_connectivity_requirement()
    source = power.rails[0].source_groups[0].endpoints[0]
    returns = PcbReturnPathsAnalysis(
        basis="Synthetic",
        domains=(
            PcbReturnDomainRequirement(
                id="bond",
                basis="Synthetic",
                topology="bonded",
                endpoints=(
                    PcbReturnEndpointRequirement(pad="J98.1", net="A", footprint="Synthetic:Port"),
                    PcbReturnEndpointRequirement(pad="J99.1", net="B", footprint="Synthetic:Port"),
                ),
                bonds=(
                    PcbReturnBondRequirement(
                        reference=source.reference,
                        footprint="Synthetic:Other" if conflict else source.footprint,
                        pad_groups=((f"{source.reference}.1", f"{source.reference}.2"),),
                    ),
                ),
            ),
        ),
    )
    if conflict:
        with pytest.raises(ValueError, match="PCB return and direct power conflict"):
            validate_return_power_identities(returns, power)
    else:
        validate_return_power_identities(returns, power)


def test_unspecified_symbol_does_not_hide_direct_power_conflict() -> None:
    from tests.test_pcb_return_schematic_identity import identity_spec

    power = power_connectivity_requirement()
    source = power.rails[0].source_groups[0].endpoints[0]
    data = identity_spec().model_dump()
    endpoints = data["domains"][0]["endpoints"]
    endpoints[0].update(
        pad=f"{source.reference}.1",
        schematic_pin=f"{source.reference}.1",
        footprint=source.footprint,
    )
    endpoints[1].update(
        pad=f"{source.reference}.2",
        schematic_pin=f"{source.reference}.2",
        footprint=source.footprint,
        schematic_identity=None,
    )
    returns = PcbReturnPathsAnalysis.model_validate(data)
    with pytest.raises(ValueError, match="PCB return and direct power conflict"):
        validate_return_power_identities(returns, power)
