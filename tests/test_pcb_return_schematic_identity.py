"""Mapped return identity rejects same-footprint substitutions."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_schematic_checks import pcb_return_schematic_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def identity_spec() -> PcbReturnPathsAnalysis:
    identity = PcbReturnSchematicIdentity(
        symbol="Synthetic:Port", part_id="PORT-A", basis="Synthetic pinout"
    )
    return PcbReturnPathsAnalysis(
        basis="Synthetic return",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic pinout",
                topology="direct",
                endpoints=tuple(
                    PcbReturnEndpointRequirement(
                        pad=f"J{n}.1",
                        schematic_pin=f"J{n}.2",
                        net="RETURN",
                        footprint="Synthetic:Port",
                        schematic_identity=identity,
                    )
                    for n in (1, 2)
                ),
            ),
        ),
    )


def identity_observed(*, part: str = "PORT-A", symbol: str = "Synthetic:Port") -> NetlistContract:
    return NetlistContract(
        components={
            f"J{n}": ComponentContract(
                value="Port", footprint="Synthetic:Port", part_id=part if n == 2 else "PORT-A"
            )
            for n in (1, 2)
        },
        component_symbols={"J1": "Synthetic:Port", "J2": symbol},
        component_pin_numbers={"J1": ("2",), "J2": ("2",)},
        complete_symbol_inventories=("J1", "J2"),
        nets={"RETURN": ("J1.2", "J2.2")},
    )


@pytest.mark.parametrize(
    ("part", "symbol", "expected"),
    [
        ("PORT-A", "Synthetic:Port", "PASS"),
        ("PORT-B", "Synthetic:Port", "FAIL"),
        ("PORT-A", "Synthetic:Other", "FAIL"),
    ],
)
def test_return_schematic_identity(part: str, symbol: str, expected: str) -> None:
    checks = {
        c.id: c.status
        for c in pcb_return_schematic_checks(
            identity_spec(), identity_observed(part=part, symbol=symbol)
        )
    }
    assert checks["pcb-return-paths/return/schematic-identity/J1.1"] == "PASS"
    assert checks["pcb-return-paths/return/schematic-identity/J2.1"] == expected
    assert checks["pcb-return-paths/return/schematic/J2.1"] == (
        "PASS" if expected == "PASS" else "NOT_RUN"
    )


def test_identity_requires_mapping() -> None:
    endpoint = identity_spec().domains[0].endpoints[0].model_dump()
    endpoint["schematic_pin"] = None
    with pytest.raises(ValidationError, match="requires an explicit schematic pin"):
        PcbReturnEndpointRequirement.model_validate(endpoint)
