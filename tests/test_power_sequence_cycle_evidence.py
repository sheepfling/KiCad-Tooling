"""Reject contradictory retained power-sequence cycle evidence."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint_power_sequence_candidate_evidence import (
    PowerSequenceCycleFindingEvidence,
)
from kicad_tooling.hwrepo.power_sequences import (
    PowerSequenceObservedCycle,
    power_sequence_observed_enable_cycles,
)
from tests.power_sequence_support import (
    power_sequence_output_cycle_map,
    power_sequence_output_cycle_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


def cycle_source() -> PowerSequenceCycleFindingEvidence:
    sequence = power_sequence_output_cycle_map(cycle=True)
    observed = power_sequence_output_cycle_netlist(cycle=True)
    return PowerSequenceCycleFindingEvidence(
        sequence_map=sequence,
        declared_dependency_cycle=False,
        observed_cycles=power_sequence_observed_enable_cycles(sequence, observed),
    )


def test_valid_cycle_evidence_is_accepted() -> None:
    assert cycle_source().observed_cycles[0].stage_ids == ("rail-a", "rail-b")


@pytest.mark.parametrize(
    "members",
    [(), ("rail-a",), ("rail-a", "rail-a"), ("rail-a", "rail-b", "rail-c"), ("unknown",)],
)
def test_invalid_cycle_groups_are_rejected(members: tuple[str, ...]) -> None:
    source = cycle_source()
    cycle = PowerSequenceObservedCycle(stage_ids=members, edges=())
    with pytest.raises(ValueError, match="cycle"):
        replace(source, observed_cycles=(cycle,))


def test_cycle_edges_and_group_uniqueness_are_checked() -> None:
    source = cycle_source()
    (cycle,) = source.observed_cycles
    with pytest.raises(ValueError, match="edges must match"):
        replace(source, observed_cycles=(replace(cycle, edges=cycle.edges[:1]),))
    with pytest.raises(ValueError, match="groups must be unique"):
        replace(source, observed_cycles=(cycle, cycle))
