"""Review common-anode and common-cathode diode junctions."""

import pytest

from kicad_tooling.hwrepo.component_opposed_series_diodes import opposed_series_diodes
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_antiparallel_diodes import antiparallel_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.opposed_series_diodes"),
]


def series_fixture(*, role: str = "A") -> NetlistContract:
    source = antiparallel_fixture()
    junction = ("D1.1", "D2.1") if role == "A" else ("D1.2", "D2.2")
    outer = ("D1.2", "D2.2") if role == "A" else ("D1.1", "D2.1")
    return source.model_copy(update={"nets": {"J": junction, "L": (outer[0],), "R": (outer[1],)}})


@pytest.mark.parametrize("role", ("A", "K"))
def test_opposed_series_diodes_are_reviewed(role: str) -> None:
    (item,) = opposed_series_diodes(series_fixture(role=role))
    assert item.references == ("D1", "D2")
    assert item.junction == "J"
    assert item.junction_role == role
    assert item.outer_nets == ("L", "R")


@pytest.mark.parametrize("case", ("aligned", "branched", "dnp", "short", "ambiguous", "open"))
def test_ineligible_series_topologies_are_quiet(case: str) -> None:
    source = series_fixture()
    if case == "aligned":
        source = source.model_copy(
            update={"nets": {"J": ("D1.1", "D2.2"), "L": ("D1.2",), "R": ("D2.1",)}}
        )
    elif case == "branched":
        extra = source.components["D1"]
        source = source.model_copy(
            update={
                "components": {**source.components, "R1": extra},
                "component_pin_numbers": {**source.component_pin_numbers, "R1": ("1", "2")},
                "nets": {**source.nets, "J": (*source.nets["J"], "R1.1"), "Z": ("R1.2",)},
            }
        )
    elif case == "dnp":
        source = source.model_copy(update={"dnp_components": ("D2",)})
    elif case == "short":
        source = source.model_copy(update={"nets": {"J": source.nets["J"], "L": ("D1.2", "D2.2")}})
    elif case == "ambiguous":
        source = source.model_copy(update={"nets": {**source.nets, "Z": ("D2.1",)}})
    else:
        source = source.model_copy(update={"nets": {"J": source.nets["J"], "L": ("D1.2",)}})
    assert not opposed_series_diodes(source)
