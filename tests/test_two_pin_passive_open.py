"""Review one-open two-terminal passives."""

from hashlib import sha256

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_open_passive import open_passive_candidates
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.models import ComponentContract, ContractCoachReport, NetlistContract
from kicad_tooling.hwrepo.two_pin_passive_open import open_two_pin_passives

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.two_pin_passive_open"),
]


def passive_open_netlist(*, state: str = "open") -> NetlistContract:
    nets = {"INPUT": ("R1.1",)}
    opens: dict[str, tuple[str, ...]] = {}
    if state == "connected":
        nets["OUTPUT"] = ("R1.2",)
    elif state == "native_open":
        opens["unconnected-R1-2"] = ("R1.2",)
    elif state == "ambiguous":
        nets["OTHER"] = ("R1.2",)
        nets["CONFLICT"] = ("R1.2",)
    return NetlistContract(
        components={"R1": ComponentContract(value="10k", footprint="Synthetic:R")},
        component_symbols={"R1": "Device:R"},
        component_pin_numbers={"R1": ("1", "2")},
        complete_symbol_inventories=("R1",) if state != "incomplete" else (),
        pin_electrical_types={"R1.1": "passive", "R1.2": "passive"},
        nets=nets,
        unconnected_nets=opens,
        dnp_components=("R1",) if state == "dnp" else (),
    )


@pytest.mark.parametrize("state", ("open", "native_open"))
def test_one_open_terminal_is_reviewed(state: str) -> None:
    observed = passive_open_netlist(state=state)
    (item,) = open_two_pin_passives(observed)
    assert item.connected_pin == "R1.1"
    assert item.open_pin == "R1.2"
    assert item.open_state == ("native_open" if state == "native_open" else "unassigned")
    (candidate,) = open_passive_candidates(observed)
    assert candidate.evidence["connected_net"] == ("INPUT",)


@pytest.mark.parametrize("state", ("connected", "ambiguous", "dnp", "incomplete"))
def test_complete_or_ineligible_passives_are_quiet(state: str) -> None:
    assert not open_two_pin_passives(passive_open_netlist(state=state))


def test_open_passive_reaches_project_lint() -> None:
    observed = passive_open_netlist()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-open-passive",
        netlist_sha256=sha256(observed.model_dump_json().encode()).hexdigest(),
        observed=observed,
    )
    report = evaluate(coach.project_id, coach, DesignLintPolicy())
    assert any(item.rule_id == "component.two_pin_passive_open" for item in report.findings)
