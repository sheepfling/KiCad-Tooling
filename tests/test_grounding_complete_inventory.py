"""Check complete native inventory for reviewed ground domains."""

import pytest

from kicad_tooling.hwrepo.electrical import grounding_checks
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("complete", (False, True))
def test_ground_inventory_is_opt_in(complete: bool) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="")},
        component_symbols={"J1": "Synthetic:Connector"},
        component_pin_numbers={"J1": ("7", "9")},
        complete_symbol_inventories=("J1",) if complete else (),
        nets={"RETURN": ("J1.7", "J1.9")},
    )
    spec = GroundingAnalysis(
        basis="Synthetic",
        domains=(GroundDomain(net="RETURN", pins=("J1.7", "J1.9")),),
        require_complete_symbol_inventory=True,
    )
    assert grounding_checks(spec, observed)[0].status == ("PASS" if complete else "FAIL")
    relaxed = spec.model_copy(update={"require_complete_symbol_inventory": False})
    assert grounding_checks(relaxed, observed)[0].status == "PASS"
