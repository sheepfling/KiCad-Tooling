"""Incomplete native resistor evidence must not certify a bypass screen."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from kicad_tooling.hwrepo.resistor_chain_coverage import incomplete_resistor_bridges
from tests.test_capacitor_discharge_path import discharge_path_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _source(nets, inventory=("1", "2")):
    observed = discharge_path_netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R2": ComponentContract(value="0.2", footprint="Synthetic:R"),
            },
            "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R2": inventory},
            "nets": nets,
        }
    )


@pytest.mark.parametrize(
    "nets, expected",
    (
        ({"A": ("R2.1",)}, ("R2",)),
        ({"B": ("R2.2",)}, ("R2",)),
        ({"A": ("R2.1",), "B": ("R2.2",)}, ()),
        ({"OTHER": ("R2.1",)}, ()),
        ({}, ()),
    ),
)
def test_partial_resistor_evidence(nets, expected):
    assert incomplete_resistor_bridges(_source(nets), ("A", "B"), 1, 1, frozenset()) == expected


def test_missing_inventory_and_ambiguous_assignment_remain_unverified():
    source = _source({"A": ("R2.1",), "B": ("R2.2",)}, inventory=())
    assert incomplete_resistor_bridges(source, ("A", "B"), 1, 1, frozenset()) == ("R2",)
    source = _source({"A": ("R2.1",), "B": ("R2.2",), "C": ("R2.2",)})
    assert incomplete_resistor_bridges(source, ("A", "B"), 1, 1, frozenset()) == ("R2",)


def test_excluded_and_out_of_bound_parts_do_not_conceal_bridges():
    source = _source({"A": ("R2.1",)})
    assert not incomplete_resistor_bridges(source, ("A", "B"), 1, 1, frozenset({"R2"}))
    assert not incomplete_resistor_bridges(source, ("A", "B"), 1, 0.1, frozenset())


def test_casefolded_duplicate_resistor_identity_is_not_a_known_bridge():
    from kicad_tooling.hwrepo.resistor_chain_paths import resistor_chain_paths

    source = _source({"A": ("R2.1",), "B": ("R2.2",)})
    source = source.model_copy(
        update={"components": {**source.components, "r2": source.components["R2"]}}
    )
    assert not resistor_chain_paths(source, ("A", "B"), 1, 1)
    assert incomplete_resistor_bridges(source, ("A", "B"), 1, 1, frozenset()) == ("R2", "r2")


def test_extra_assigned_pin_cannot_certify_a_chain() -> None:
    from kicad_tooling.hwrepo.resistor_chain_paths import resistor_chain_paths

    source = _source({"A": ("R2.1",), "B": ("R2.2",), "C": ("R2.3",)})
    assert not resistor_chain_paths(source, ("A", "B"), 1, 1)
    assert incomplete_resistor_bridges(source, ("A", "B"), 1, 1, frozenset()) == ("R2",)


def test_missing_symbol_cannot_certify_a_chain() -> None:
    from kicad_tooling.hwrepo.resistor_chain_paths import resistor_chain_paths

    source = _source({"A": ("R2.1",), "B": ("R2.2",)})
    source = source.model_copy(
        update={
            "component_symbols": {
                key: value for key, value in source.component_symbols.items() if key != "R2"
            }
        }
    )
    assert not resistor_chain_paths(source, ("A", "B"), 1, 1)
    assert incomplete_resistor_bridges(source, ("A", "B"), 1, 1, frozenset()) == ("R2",)
