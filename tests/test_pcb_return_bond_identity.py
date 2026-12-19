"""Mapped return bonds retain their reviewed schematic identity."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_schematic_checks import pcb_return_schematic_checks
from tests.design_lint_fixtures.pcb_return_paths import NET_TIE, domain, endpoint

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _bond() -> PcbReturnBondRequirement:
    return PcbReturnBondRequirement(
        reference="NT1",
        footprint=NET_TIE,
        pad_groups=(("NT1.1", "NT1.2"),),
        schematic_nets={"NT1.1": "A", "NT1.2": "B"},
        schematic_identity=PcbReturnSchematicIdentity(
            symbol="Synthetic:Tie", part_id="TIE-A", basis="Synthetic reviewed bond"
        ),
    )


@pytest.mark.parametrize("part", ("TIE-A", "TIE-B"))
def test_bond_identity_gates_mapped_assignments(part: str) -> None:
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic",
        domains=(
            domain(
                topology="bonded",
                endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "B")),
                bonds=(_bond(),),
            ),
        ),
    )
    observed = NetlistContract(
        components={"NT1": ComponentContract(value="Tie", footprint=NET_TIE, part_id=part)},
        component_symbols={"NT1": "Synthetic:Tie"},
        component_pin_numbers={"NT1": ("1", "2")},
        complete_symbol_inventories=("NT1",),
        nets={"A": ("NT1.1",), "B": ("NT1.2",)},
    )
    checks = {c.id: c.status for c in pcb_return_schematic_checks(spec, observed)}
    prefix = "pcb-return-paths/pwm-return"
    assert checks[f"{prefix}/bond-schematic-identity/NT1"] == (
        "PASS" if part == "TIE-A" else "FAIL"
    )
    for pin in ("NT1.1", "NT1.2"):
        assert checks[f"{prefix}/bond-schematic/{pin}"] == (
            "PASS" if part == "TIE-A" else "NOT_RUN"
        )


@pytest.mark.parametrize(
    "change",
    [
        {"schematic_nets": {}},
        {
            "schematic_identity": {
                "symbol": "Synthetic:Tie",
                "part_id": "TIE-A",
                "basis": "Synthetic",
                "pin_function": "GND",
            }
        },
    ],
)
def test_bond_identity_requires_mapping_and_component_scope(change: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="Bond schematic identity"):
        PcbReturnBondRequirement.model_validate(_bond().model_dump() | change)
