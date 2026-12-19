"""Review independent native power outputs sharing a net."""

import pytest

from kicad_tooling.hwrepo.component_power_output_groups import (
    shared_power_output_candidates,
    shared_power_outputs,
)
from tests.design_lint_fixtures.power_output_groups import power_output_netlist

RULE = "component.power_outputs_share_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def test_distinct_fitted_outputs_share_net() -> None:
    observed = power_output_netlist()
    (source,) = shared_power_outputs(observed)
    assert source.pins == ("U1.1", "U2.1")
    (candidate,) = shared_power_output_candidates(observed)
    assert candidate.evidence == {"net": ("RAIL",), "outputs": source.pins}


def test_separate_or_unreliable_outputs_are_quiet() -> None:
    observed = power_output_netlist()
    assert not shared_power_outputs(power_output_netlist(shared=False))
    assert not shared_power_outputs(observed.model_copy(update={"dnp_components": ("U2",)}))
    assert not shared_power_outputs(observed, ("U2",))
    assert not shared_power_outputs(
        observed.model_copy(update={"unconnected_nets": {"open": ("U2.1",)}})
    )
    assert not shared_power_outputs(
        observed.model_copy(update={"nets": {**observed.nets, "OTHER": ("U2.1",)}})
    )


def test_output_order_is_stable() -> None:
    observed = power_output_netlist()
    reordered = observed.model_copy(update={"nets": {"RAIL": ("U2.1", "U1.1")}})
    assert shared_power_outputs(observed) == shared_power_outputs(reordered)
