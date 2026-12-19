"""Review fitted passives with both terminals open."""

import pytest

from kicad_tooling.hwrepo.design_lint_isolated_passive import isolated_passive_candidates
from kicad_tooling.hwrepo.two_pin_passive_isolated import isolated_two_pin_passives
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.two_pin_passive_isolated"),
]


@pytest.mark.parametrize("explicit", (False, True))
def test_both_open_terminals_are_reviewed(explicit: bool) -> None:
    observed = passive_open_netlist()
    observed = observed.model_copy(
        update={
            "nets": {},
            "unconnected_nets": {"unconnected": ("R1.1", "R1.2")} if explicit else {},
        }
    )
    (item,) = isolated_two_pin_passives(observed)
    assert item.pins == ("R1.1", "R1.2")
    assert item.states == (("native_open",) * 2 if explicit else ("unassigned",) * 2)
    (candidate,) = isolated_passive_candidates(observed)
    assert candidate.evidence["pins"] == item.pins


@pytest.mark.parametrize("state", ("open", "connected", "ambiguous", "dnp", "incomplete"))
def test_connected_or_ineligible_passives_are_quiet(state: str) -> None:
    assert not isolated_two_pin_passives(passive_open_netlist(state=state))
