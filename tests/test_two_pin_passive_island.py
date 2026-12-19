"""Review passives connected only to two separate singleton nets."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_passive_islands import passive_island_candidates
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.two_pin_passive_island import isolated_passive_net_pairs
from tests.design_lint_fixtures import coach
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.two_pin_passive_island"),
]


def island_fixture() -> NetlistContract:
    return passive_open_netlist(state="connected").model_copy(
        update={"nets": {"Net-(R1-Pad1)": ("R1.1",), "Net-(R1-Pad2)": ("R1.2",)}}
    )


def test_separate_singleton_nets_are_reviewed() -> None:
    observed = island_fixture()
    (item,) = isolated_passive_net_pairs(observed)
    (candidate,) = passive_island_candidates(observed)
    assert candidate.evidence["terminal_nets"] == item.nets
    assert item.pins == ("R1.1", "R1.2")
    report = evaluate("synthetic-island", coach(observed), DesignLintPolicy())
    assert not any(f.rule_id == candidate.rule_id for f in report.findings)


@pytest.mark.parametrize(
    "nets",
    (
        {"A": ("R1.1", "U1.1"), "B": ("R1.2",)},
        {"A": ("R1.1",), "B": ("R1.2", "U1.2")},
        {"A": ("R1.1", "R1.2")},
        {"A": ("R1.1",)},
    ),
)
def test_connected_or_open_controls_are_quiet(nets: dict[str, tuple[str, ...]]) -> None:
    assert not isolated_passive_net_pairs(island_fixture().model_copy(update={"nets": nets}))
