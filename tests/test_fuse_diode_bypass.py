"""Review direct diode branches across fitted fuses."""

import pytest

from kicad_tooling.hwrepo.component_fuse_diode_bypass import fuse_diode_bypasses
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_fuse_diode_bypass import fuse_diode_bypass_candidates
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_antiparallel_diodes import antiparallel_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.fuse_diode_bypass"),
]


def fuse_diode_fixture() -> NetlistContract:
    source = antiparallel_fixture()
    return source.model_copy(
        update={
            "components": {"D1": source.components["D1"], "F1": source.components["D2"]},
            "component_symbols": {"D1": "Device:D", "F1": "Device:Fuse"},
            "component_pin_numbers": {"D1": ("1", "2"), "F1": ("1", "2")},
            "complete_symbol_inventories": ("D1", "F1"),
            "pin_functions": {"D1.1": "A", "D1.2": "K"},
            "pin_electrical_types": {
                "D1.1": "passive",
                "D1.2": "passive",
                "F1.1": "passive",
                "F1.2": "passive",
            },
            "nets": {"A": ("D1.1", "F1.1"), "B": ("D1.2", "F1.2")},
        }
    )


def test_fuse_diode_branch_is_reviewed() -> None:
    (item,) = fuse_diode_bypasses(fuse_diode_fixture())
    assert (item.fuse, item.diode, item.anode_net, item.cathode_net) == ("F1", "D1", "A", "B")


def test_diode_reversal_reopens_review() -> None:
    source = fuse_diode_fixture()
    (original,) = fuse_diode_bypass_candidates(source)
    swapped = source.model_copy(update={"nets": {"A": ("D1.2", "F1.1"), "B": ("D1.1", "F1.2")}})
    (changed,) = fuse_diode_bypass_candidates(swapped)
    assert fingerprint(original) != fingerprint(changed)


@pytest.mark.parametrize("case", ("dnp", "separate", "ambiguous", "unsupported", "incomplete"))
def test_ineligible_fuse_diode_branches_are_quiet(case: str) -> None:
    source = fuse_diode_fixture()
    if case == "dnp":
        source = source.model_copy(update={"dnp_components": ("F1",)})
    elif case == "separate":
        source = source.model_copy(
            update={"nets": {"A": ("D1.1", "F1.1"), "B": ("D1.2",), "C": ("F1.2",)}}
        )
    elif case == "ambiguous":
        source = source.model_copy(update={"nets": {**source.nets, "C": ("D1.1",)}})
    elif case == "unsupported":
        source = source.model_copy(
            update={"component_symbols": {"D1": "Device:D_Zener", "F1": "Device:Fuse"}}
        )
    else:
        source = source.model_copy(update={"complete_symbol_inventories": ("D1",)})
    assert not fuse_diode_bypasses(source)
