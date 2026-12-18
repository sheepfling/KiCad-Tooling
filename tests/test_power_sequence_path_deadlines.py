"""End-to-end enable deadlines span multiple reviewed sequence edges."""

from typing import Any

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap, power_sequence_map_sha256
from kicad_tooling.hwrepo.power_sequence_paths import (
    power_sequence_path_bounds,
    power_sequence_path_issues,
)
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import power_sequence_map, power_sequence_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _path_data() -> dict[str, Any]:
    data = power_sequence_map().model_dump()
    stages = list(data["stages"])
    data["stages"] = stages
    stages[0]["timing"] = {
        "output_valid_latest_ms": 0.3,
        "power_good_earliest_ms": 0.2,
        "power_good_latest_ms": 0.5,
        "basis": "Synthetic stage A",
    }
    stages[1]["power_good"] = {**stages[1]["output"], "pin": "U2.3", "net": "GOOD_B"}
    stages[1]["timing"] = {
        "output_valid_latest_ms": 0.4,
        "power_good_earliest_ms": 0.3,
        "power_good_latest_ms": 0.7,
        "basis": "Synthetic stage B",
    }
    third = {**stages[1], "id": "rail-c", "power_good": None, "timing": None}
    for role, pin, net in (("output", "2", "RAIL_C"), ("enable", "1", "GOOD_B")):
        third[role] = {
            **stages[1][role],
            "reference": "U3",
            "pin": f"U3.{pin}",
            "net": net,
            "part_id": "SYNTH-REG-C",
        }
    stages.append(third)
    deps = list(data["dependencies"])
    data["dependencies"] = deps
    deps[0]["timing"] = {
        "propagation_minimum_ms": 0.1,
        "propagation_maximum_ms": 0.2,
        "enable_deadline_ms": 2,
        "required_separation_ms": 0,
        "basis": "Synthetic A to B",
    }
    deps.append(
        {
            **deps[0],
            "id": "b-to-c",
            "predecessor_stage": "rail-b",
            "successor_stage": "rail-c",
            "signal_net": "GOOD_B",
            "timing": {**deps[0]["timing"], "propagation_maximum_ms": 0.3},
        }
    )
    data["path_deadlines"] = [
        {
            "id": "startup",
            "dependency_ids": ("rail-a-before-rail-b", "b-to-c"),
            "latest_enable_ms": 1.7,
            "basis": "Synthetic system deadline",
        }
    ]
    data["stages"] = tuple(stages)
    data["dependencies"] = tuple(deps)
    data["path_deadlines"] = tuple(data["path_deadlines"])
    return data


@pytest.mark.parametrize(("deadline", "fails"), ((1.7, False), (1.69, True), (2, False)))
def test_path_deadline_sums_worst_case_delays(deadline: float, fails: bool) -> None:
    data = _path_data()
    data["path_deadlines"][0]["latest_enable_ms"] = deadline
    sequence = PowerSequenceMap.model_validate(data)
    stage, delay = power_sequence_path_bounds(sequence, sequence.path_deadlines[0])
    assert stage == "rail-c"
    assert str(delay) == "17/10"
    assert bool(power_sequence_path_issues(sequence)) == fails
    observed = power_sequence_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U3": observed.components["U2"].model_copy(update={"part_id": "SYNTH-REG-C"}),
            },
            "component_symbols": {
                **observed.component_symbols,
                "U3": observed.component_symbols["U2"],
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "U3": ("1", "2")},
            "nets": {**observed.nets, "GOOD_B": ("U2.3", "U3.1"), "RAIL_C": ("U3.2",)},
        }
    )
    mismatches = power_sequence_mismatches(sequence, observed)
    assert bool(mismatches) == fails
    if fails:
        assert mismatches[0].stage_id == "rail-c"
        assert "path deadline" in mismatches[0].issues[0]
    changed = sequence.model_copy(update={"path_deadlines": ()})
    assert power_sequence_map_sha256(sequence) != power_sequence_map_sha256(changed)


@pytest.mark.parametrize("fault", ("unknown", "reversed", "repeated", "missing-bound"))
def test_path_requires_connected_unique_bounded_edges(fault: str) -> None:
    data = _path_data()
    path = data["path_deadlines"][0]
    ids = path["dependency_ids"]
    if fault == "unknown":
        path["dependency_ids"] = (ids[0], "unknown")
    elif fault == "reversed":
        path["dependency_ids"] = tuple(reversed(ids))
    elif fault == "repeated":
        path["dependency_ids"] = (ids[0], ids[0])
    else:
        data["stages"][0]["timing"]["power_good_latest_ms"] = None
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
