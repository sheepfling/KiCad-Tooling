"""Mapped sequencing must reject contradictory native pin evidence."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.power_sequences import (
    power_sequence_mismatches,
    power_sequence_observed_enable_cycles,
)
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_map,
    power_sequence_netlist,
    power_sequence_output_cycle_map,
    power_sequence_output_cycle_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("pin", ("U1.2", "U1.3", "U2.1"))
def test_explicitly_open_mapped_endpoint_cannot_satisfy_sequence(pin: str) -> None:
    observed = power_sequence_netlist()
    sequence = power_sequence_map()
    contradictory = observed.model_copy(update={"unconnected_nets": {"open": (pin.lower(),)}})
    assert not power_sequence_mismatches(sequence, observed)
    mismatches = power_sequence_mismatches(sequence, contradictory)
    assert len(mismatches) == 1
    assert f"{pin} is explicitly unconnected in native evidence" in mismatches[0].issues
    report = lint_report(contradictory, sequence)
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert mismatches[0].issues[0] in finding.evidence["issues"]


def test_open_mapped_endpoint_cannot_establish_observed_cycle() -> None:
    sequence = power_sequence_output_cycle_map(cycle=True)
    observed = power_sequence_output_cycle_netlist(cycle=True)
    assert power_sequence_observed_enable_cycles(sequence, observed)
    contradictory = observed.model_copy(update={"unconnected_nets": {"open": ("U2.1",)}})
    assert not power_sequence_observed_enable_cycles(sequence, contradictory)
    assert power_sequence_mismatches(sequence, contradictory)
