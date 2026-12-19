"""Ambiguous native evidence cannot establish repeated connector roles."""

import pytest

from kicad_tooling.hwrepo.connector_identity import similar_connector_pin_groups
from tests.design_lint_fixtures import cross_symbol_returns

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function"),
]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("conflict", ["assignment", "function", "symbol"])
def test_ambiguous_return_cannot_establish_a_comparison(conflict: str, reverse: bool) -> None:
    source = cross_symbol_returns()
    field, extra = {
        "assignment": ("nets", {"OTHER": ("J2.7",)}),
        "function": ("pin_functions", {"j2.7": "GND"}),
        "symbol": ("component_symbols", {"j2": "Synthetic:Other"}),
    }[conflict]
    values = {**getattr(source, field), **extra}
    if reverse:
        values = dict(reversed(tuple(values.items())))
    observed = source.model_copy(update={field: values})
    assert not similar_connector_pin_groups(observed)


def test_unambiguous_split_and_common_controls() -> None:
    assert len(similar_connector_pin_groups(cross_symbol_returns())) == 1
    assert not similar_connector_pin_groups(cross_symbol_returns(common=True))


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("conflict", ["repeated_node", "type_alias", "no_connect"])
def test_unreliable_native_contact_cannot_establish_a_comparison(
    conflict: str, reverse: bool
) -> None:
    source = cross_symbol_returns()
    if conflict == "repeated_node":
        field = "nets"
        values = {**source.nets, "SERIAL_RETURN": ("J2.7", "J2.7")}
    else:
        field = "pin_electrical_types"
        values = (
            {"J2.7": "no_connect"}
            if conflict == "no_connect"
            else {"J2.7": "passive", "j2.7": "power_in"}
        )
    if reverse:
        values = dict(reversed(tuple(values.items())))
    assert not similar_connector_pin_groups(source.model_copy(update={field: values}))
