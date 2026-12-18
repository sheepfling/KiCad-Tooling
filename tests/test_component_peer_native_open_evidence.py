"""Peer comparisons distinguish native opens from conflicting evidence."""

import pytest

from kicad_tooling.hwrepo.component_power_input_peer_scan import (
    scan_component_peer_power_input_open_assignments,
)
from tests.component_peer_power_input_support import named_peer_power_input_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


def test_explicit_open_is_reviewed_as_open() -> None:
    source = named_peer_power_input_netlist(assignments=("RAIL", None))
    source = source.model_copy(update={"unconnected_nets": {"open": ("U2.1",)}})
    scan = scan_component_peer_power_input_open_assignments(source)
    assert len(scan.outliers) == 1
    assert scan.outliers[0].assignments["U2.1"] == ()


@pytest.mark.parametrize("conflict", ("open", "spelling"))
def test_conflicting_native_evidence_withholds_peer_comparison(conflict: str) -> None:
    source = named_peer_power_input_netlist(assignments=("RAIL", None))
    if conflict == "open":
        source = source.model_copy(update={"unconnected_nets": {"open": ("U1.1",)}})
    else:
        source = source.model_copy(
            update={"pin_functions": {**source.pin_functions, "u1.1": "BIAS_IN"}}
        )
    scan = scan_component_peer_power_input_open_assignments(source)
    assert not scan.outliers
    assert scan.ambiguous_assignment_pin_group_count >= 1
