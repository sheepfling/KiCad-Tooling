"""Reject ambiguous project-authored sequencing maps before evaluating a board."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.power_sequence_support import power_sequence_map, power_sequence_output_cycle_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("fault", ("duplicate-output", "identity", "pin-net"))
def test_map_rejects_conflicting_stage_evidence(fault: str) -> None:
    data = power_sequence_output_cycle_map(cycle=False).model_dump()
    first, second, _ = data["stages"]
    if fault == "duplicate-output":
        second["output"] = dict(first["output"])
        for role in ("power_good", "enable"):
            second[role].update(
                reference="U1",
                pin=f"U1.{5 if role == 'power_good' else 6}",
                part_id=first["output"]["part_id"],
            )
    elif fault == "identity":
        second["output"]["reference"] = "U1"
        second["output"]["pin"] = "U1.4"
        second["output"]["part_id"] = "OTHER-PART"
        for role in ("power_good", "enable"):
            second[role].update(
                reference="U1", pin=f"U1.{5 if role == 'power_good' else 6}", part_id="OTHER-PART"
            )
    else:
        second["output"]["reference"] = "U1"
        second["output"]["pin"] = "U1.3"
        second["output"]["part_id"] = first["output"]["part_id"]
        for role in ("power_good", "enable"):
            second[role].update(
                reference="U1",
                pin=f"U1.{5 if role == 'power_good' else 6}",
                part_id=first["output"]["part_id"],
            )
    with pytest.raises(
        ValidationError,
        match={
            "duplicate-output": "output pins must be unique",
            "identity": "identities must agree",
            "pin-net": "pin net assignments must agree",
        }[fault],
    ):
        PowerSequenceMap.model_validate(data)


def test_consistent_maps_and_shared_signal_nets_remain_valid() -> None:
    for sequence in (power_sequence_map(), power_sequence_output_cycle_map(cycle=False)):
        assert PowerSequenceMap.model_validate(sequence.model_dump()) == sequence


def test_always_on_stage_cannot_require_power_good_enable_dependency() -> None:
    data = power_sequence_map().model_dump()
    data["stages"][1]["enable_control"] = "always_on"
    with pytest.raises(ValidationError, match="cannot be always on"):
        PowerSequenceMap.model_validate(data)
