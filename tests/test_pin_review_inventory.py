"""Complete reviewed symbol pin inventory controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


def inventory_spec() -> PinConnectivityAnalysis:
    return PinConnectivityAnalysis(
        basis="Synthetic reviewed inventory",
        reviewed_pin_inventories={"J1": ("1", "2")},
        rules=(
            PinRelationshipRule(id="used", basis="Synthetic", topology="assigned", pins=("J1.1",)),
            PinRelationshipRule(
                id="unused", basis="Synthetic", topology="unconnected", pins=("J1.2",)
            ),
        ),
    )


@pytest.mark.parametrize(
    ("numbers", "status"),
    ((("1", "2"), "PASS"), (("1", "2", "3"), "FAIL"), (("1",), "FAIL"), (None, "FAIL")),
)
def test_native_inventory_matches_review(numbers: tuple[str, ...] | None, status: str) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="")},
        component_pin_numbers={"J1": numbers} if numbers else {},
        complete_symbol_inventories=("J1",) if numbers else (),
        nets={"RAIL": ("J1.1",)},
    )
    checks = pin_relationship_checks(inventory_spec(), observed)
    assert checks[0].id == "pin-connectivity/inventory/J1" and checks[0].status == status


def test_inventory_requires_explicit_pin_dispositions() -> None:
    spec = inventory_spec()
    with pytest.raises(ValidationError, match="without relationship rules"):
        PinConnectivityAnalysis(
            basis="Synthetic", rules=(spec.rules[0],), reviewed_pin_inventories={"J1": ("1", "2")}
        )


def test_inventory_rejects_duplicate_pin_numbers() -> None:
    spec = inventory_spec()
    with pytest.raises(ValidationError, match="unique exact pin numbers"):
        PinConnectivityAnalysis(
            basis="Synthetic", rules=spec.rules, reviewed_pin_inventories={"J1": ("1", "1")}
        )


def test_inventory_rejects_undeclared_rule_pins() -> None:
    spec = inventory_spec()
    extra = PinRelationshipRule(id="extra", basis="Synthetic", topology="assigned", pins=("J1.3",))
    with pytest.raises(ValidationError, match="excludes referenced pins"):
        PinConnectivityAnalysis(
            basis="Synthetic",
            rules=(*spec.rules, extra),
            reviewed_pin_inventories={"J1": ("1", "2")},
        )
