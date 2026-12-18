"""Synthetic three-stage power sequence path fixtures."""

from typing import Any

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.power_sequence_support import power_sequence_map, power_sequence_netlist


def path_deadline_data() -> dict[str, Any]:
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


def path_netlist() -> NetlistContract:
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
    return observed
