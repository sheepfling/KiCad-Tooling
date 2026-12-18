"""Require population for explicitly unused schematic pins when requested."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    ("dnp", "required", "status"),
    ((False, False, "PASS"), (True, False, "PASS"), (False, True, "PASS"), (True, True, "FAIL")),
)
def test_unused_pin_population_policy(dnp: bool, required: bool, status: str) -> None:
    observed = NetlistContract(
        components={"U1": ComponentContract(value="Synthetic", footprint="")},
        component_symbols={"U1": "Synthetic:Component"},
        component_pin_numbers={"U1": ("1", "2")},
        complete_symbol_inventories=("U1",),
        dnp_components=("U1",) if dnp else (),
        nets={"RAIL": ("U1.1",)},
    )
    spec = PinConnectivityAnalysis(
        basis="Synthetic",
        rules=(
            PinRelationshipRule(
                id="unused",
                basis="Synthetic",
                topology="unconnected",
                pins=("U1.2",),
                require_fitted_components=required,
                require_complete_symbol_inventory=True,
            ),
        ),
    )
    check = pin_relationship_checks(spec, observed)[0]
    assert check.status == status
    if status == "FAIL":
        assert "U1.2" in check.detail and "DNP" in check.detail
