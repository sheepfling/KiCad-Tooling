"""Review fitted fuse pairs sharing both native nets."""

import pytest

from kicad_tooling.hwrepo.component_parallel_fuses import parallel_fuses
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_fuse_zero_ohm_bypass import bypass_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.parallel_fuses"),
]


def parallel_fuse_fixture() -> NetlistContract:
    source = bypass_fixture()
    return source.model_copy(
        update={"component_symbols": {"F1": "Device:Fuse", "R1": "Device:Polyfuse"}}
    )


def test_parallel_fuses_are_reviewed() -> None:
    (item,) = parallel_fuses(parallel_fuse_fixture())
    assert item.references == ("F1", "R1")
    assert item.nets == ("A", "B")


@pytest.mark.parametrize("case", ("separate", "dnp", "open", "same_net"))
def test_ineligible_or_separate_fuses_are_quiet(case: str) -> None:
    source = parallel_fuse_fixture()
    if case == "dnp":
        source = source.model_copy(update={"dnp_components": ("R1",)})
    elif case == "open":
        source = source.model_copy(update={"nets": {"A": ("F1.1", "R1.2"), "B": ("F1.2",)}})
    elif case == "same_net":
        source = source.model_copy(update={"nets": {"A": ("F1.1", "F1.2", "R1.1", "R1.2")}})
    else:
        source = source.model_copy(
            update={"nets": {"A": ("F1.1", "R1.2"), "B": ("F1.2",), "C": ("R1.1",)}}
        )
    assert not parallel_fuses(source)
