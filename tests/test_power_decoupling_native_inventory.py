"""A malformed capacitor cannot suppress the rail review."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.power_decoupling import ic_power_rails_without_fitted_capacitors
from tests.design_lint_fixtures import ic_power_decoupling_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.ic_rail_without_fitted_capacitor"),
]


@pytest.mark.parametrize("inventory", (None, ("1",), ("1", "2", "3"), ("1", "1"), ("a", "A")))
def test_incomplete_or_non_two_pin_inventory_cannot_clear_review(
    inventory: tuple[str, ...] | None,
) -> None:
    source = ic_power_decoupling_fixture(capacitor_net="+3V3")
    inventories = dict(source.component_pin_numbers)
    if inventory is None:
        del inventories["C1"]
    else:
        inventories["C1"] = inventory
    observed = source.model_copy(update={"component_pin_numbers": inventories})
    assert [gap.net for gap in ic_power_rails_without_fitted_capacitors(observed)] == ["+3V3"]


def test_ambiguous_capacitor_assignment_cannot_clear_review() -> None:
    source = ic_power_decoupling_fixture(capacitor_net="+3V3")
    observed = source.model_copy(update={"nets": {**source.nets, "OTHER": ("c1.2",)}})
    assert [gap.net for gap in ic_power_rails_without_fitted_capacitors(observed)] == ["+3V3"]


def test_uninventoried_capacitor_pin_cannot_clear_review() -> None:
    source = ic_power_decoupling_fixture(capacitor_net="+3V3")
    observed = source.model_copy(update={"nets": {**source.nets, "OTHER": ("C1.3",)}})
    assert [gap.net for gap in ic_power_rails_without_fitted_capacitors(observed)] == ["+3V3"]


def test_two_pin_inventory_and_distinct_nets_clear_review() -> None:
    source = ic_power_decoupling_fixture(capacitor_net="+3V3")
    assert not ic_power_rails_without_fitted_capacitors(source)


def test_inventory_order_and_reference_case_do_not_change_result() -> None:
    source = ic_power_decoupling_fixture(capacitor_net="+3V3")
    observed = source.model_copy(
        update={"component_pin_numbers": {"U1": ("1", "2"), "c1": ("2", "1")}}
    )
    assert ic_power_rails_without_fitted_capacitors(observed) == (
        ic_power_rails_without_fitted_capacitors(source)
    )


@pytest.mark.parametrize("extra_pin", ("C1.3", "c1.4"))
def test_extra_native_assignment_cannot_clear_review(extra_pin: str) -> None:
    source = ic_power_decoupling_fixture(capacitor_net="+3V3")
    observed = source.model_copy(update={"nets": {**source.nets, "OTHER": (extra_pin,)}})
    assert [gap.net for gap in ic_power_rails_without_fitted_capacitors(observed)] == ["+3V3"]
