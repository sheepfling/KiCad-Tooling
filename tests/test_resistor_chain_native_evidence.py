"""Ambiguous resistor terminals cannot establish a complete parallel network."""

import pytest

from kicad_tooling.hwrepo.resistor_chain_coverage import incomplete_resistor_bridges
from kicad_tooling.hwrepo.resistor_mapped_tolerance import mapped_minimum_resistance
from kicad_tooling.hwrepo.resistor_parallel_chains import (
    parallel_chain_result,
    parallel_resistor_chains,
)
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
from tests.test_resistor_parallel_chains import branch_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("fault", ("repeated", "no-connect", "spelling", "open"))
def test_contradictory_terminal_leaves_bridge_unresolved(fault: str) -> None:
    source = branch_netlist()
    if fault == "repeated":
        update = {"nets": {**source.nets, "A": (*source.nets["A"], "R1.1")}}
    elif fault == "no-connect":
        update = {"pin_electrical_types": {"R1.1": "no_connect"}}
    elif fault == "spelling":
        update = {"pin_functions": {"r1.1": "1"}}
    else:
        update = {"unconnected_nets": {"open": ("R1.1",)}}
    changed = source.model_copy(update=update)
    result = parallel_resistor_chains(changed, ("A", "B"), 2, frozenset())
    assert ("R1", "R2") not in result.branches
    assert "R1" in incomplete_resistor_bridges(changed, ("A", "B"), 2, None, frozenset())
    assert parallel_chain_result(result, 1)[0] == "NOT_RUN"
    control = parallel_resistor_chains(source, ("A", "B"), 2, frozenset())
    assert parallel_chain_result(control, 1)[0] == "FAIL"
    assert parallel_chain_result(control, 0.79)[0] == "PASS"


def test_tolerance_replay_rejects_changed_native_terminal_evidence() -> None:
    source = branch_netlist()
    branches = (("R1", "R2"), ("R3", "R4"))
    tolerances = tuple(
        ResistorTolerance(reference=ref, fraction=0.1, basis="Synthetic")
        for ref in source.components
    )
    assert mapped_minimum_resistance(source, ("A", "B"), branches, tolerances) is not None
    changed = source.model_copy(update={"pin_electrical_types": {"R1.1": "no_connect"}})
    assert mapped_minimum_resistance(changed, ("A", "B"), branches, tolerances) is None
