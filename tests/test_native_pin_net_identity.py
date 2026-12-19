"""Reliable pin evidence must not conflate case-variant native nets."""

import pytest

from kicad_tooling.hwrepo.native_pin_evidence import reliable_native_pin_assignments
from tests.design_lint_fixtures.bjt_terminal_order import bjt_terminal_order_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("reverse", (False, True))
def test_case_variant_native_nets_cannot_establish_a_unique_assignment(reverse: bool) -> None:
    observed = bjt_terminal_order_netlist()
    nets = {**observed.nets, "gnd": ("Q1.1",)}
    if reverse:
        nets = dict(reversed(tuple(nets.items())))
    ambiguous = observed.model_copy(update={"nets": nets})

    assert "q1.2" in reliable_native_pin_assignments(observed)
    assert "q1.2" not in reliable_native_pin_assignments(ambiguous)
    assert "q1.1" not in reliable_native_pin_assignments(ambiguous)


def test_exact_net_policy_preserves_distinct_native_names() -> None:
    observed = bjt_terminal_order_netlist()
    distinct = observed.model_copy(update={"nets": {**observed.nets, "gnd": ("Q1.1",)}})
    assert "q1.2" in reliable_native_pin_assignments(distinct, exact_net_names=True)
    assert "q1.1" not in reliable_native_pin_assignments(distinct, exact_net_names=True)
