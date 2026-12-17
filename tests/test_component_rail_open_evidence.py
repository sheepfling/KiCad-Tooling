"""Contradictory native terminal evidence cannot establish rail ordering."""

import pytest

from kicad_tooling.hwrepo.component_bjt_terminal_order import (
    bjts_with_unusual_collector_emitter_rail_order,
)
from kicad_tooling.hwrepo.component_diode_rail_orientation import (
    diodes_with_anode_below_cathode_on_named_rails,
)
from kicad_tooling.hwrepo.component_mosfet_terminal_order import (
    mosfets_with_unusual_drain_source_rail_order,
)
from kicad_tooling.hwrepo.component_named_rail_terminal import validate_named_rail_terminal
from kicad_tooling.hwrepo.component_polarized_capacitor_orientation import (
    polarized_capacitors_on_reversed_named_rails,
)
from tests.design_lint_fixtures.bjt_terminal_order import bjt_terminal_order_netlist
from tests.design_lint_fixtures.diode_rail_orientation import netlist as diode_netlist
from tests.design_lint_fixtures.mosfet_terminal_order import mosfet_terminal_order_netlist
from tests.design_lint_fixtures.polarized_capacitor import netlist as capacitor_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    "case",
    ("bjt", "mosfet", "diode", "capacitor"),
)
def test_explicit_open_terminal_cannot_establish_rail_order(case: str) -> None:
    if case == "bjt":
        observed = bjt_terminal_order_netlist()
        scan = bjts_with_unusual_collector_emitter_rail_order
    elif case == "mosfet":
        observed = mosfet_terminal_order_netlist()
        scan = mosfets_with_unusual_drain_source_rail_order
    elif case == "diode":
        observed = diode_netlist()
        scan = diodes_with_anode_below_cathode_on_named_rails
    else:
        observed = capacitor_netlist()
        scan = polarized_capacitors_on_reversed_named_rails
    candidates = scan(observed)
    assert candidates
    evidence = candidates[0].evidence
    pins = {value[0] for key, value in evidence.items() if key.endswith("_pin") and len(value) == 1}
    assert len(pins) >= 2
    for pin in pins:
        contradictory = observed.model_copy(update={"unconnected_nets": {"open": (pin,)}})
        assert scan(contradictory) == ()
    unrelated = observed.model_copy(update={"unconnected_nets": {"open": ("J9.1",)}})
    assert len(scan(unrelated)) == len(candidates)


def test_retained_terminal_evidence_rejects_a_new_open_report() -> None:
    observed = mosfet_terminal_order_netlist()
    candidate = mosfets_with_unusual_drain_source_rail_order(observed)[0]
    source = candidate.source_evidence.source
    contradictory = observed.model_copy(update={"unconnected_nets": {"open": (source.pin,)}})
    with pytest.raises(ValueError, match="explicitly unconnected"):
        validate_named_rail_terminal(contradictory, source, expected_pin=source.pin)
