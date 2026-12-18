"""Synthetic diamond of reviewed startup dependencies."""

from typing import Any

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.power_sequence_path_support import path_deadline_data, path_netlist


def join_deadline_data() -> dict[str, Any]:
    data = path_deadline_data()
    branch = dict(data["stages"][1])
    branch.update(id="rail-d")
    for role, pin, net in (
        ("output", "2", "RAIL_D"),
        ("power_good", "3", "GOOD_B"),
        ("enable", "1", "GOOD_A"),
    ):
        branch[role] = {
            **branch[role],
            "reference": "U4",
            "pin": f"U4.{pin}",
            "part_id": "SYNTH-REG-D",
            "net": net,
        }
    branch["timing"] = {
        **branch["timing"],
        "power_good_earliest_ms": 0.4,
        "power_good_latest_ms": 0.9,
    }
    data["stages"] = (*data["stages"], branch)
    first, second = data["dependencies"]
    data["dependencies"] = (
        first,
        second,
        {**first, "id": "a-to-d", "successor_stage": "rail-d"},
        {**second, "id": "d-to-c", "predecessor_stage": "rail-d"},
    )
    data["path_deadlines"] = (
        *data["path_deadlines"],
        {
            "id": "alternate",
            "dependency_ids": ("rail-a-before-rail-b", "b-to-c"),
            "latest_enable_ms": 2,
            "basis": "Synthetic path",
        },
    )
    data["path_deadlines"][1]["dependency_ids"] = ("a-to-d", "d-to-c")
    data["join_deadlines"] = (
        {
            "id": "both-ready",
            "path_ids": ("startup", "alternate"),
            "latest_enable_ms": 1.9,
            "earliest_enable_ms": 0.8,
            "basis": "Synthetic controller requires both power-good signals",
        },
    )
    return data


def join_netlist() -> NetlistContract:
    observed = path_netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U4": observed.components["U2"].model_copy(update={"part_id": "SYNTH-REG-D"}),
            },
            "component_symbols": {
                **observed.component_symbols,
                "U4": observed.component_symbols["U2"],
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "U4": ("1", "2", "3")},
            "nets": {
                **observed.nets,
                "GOOD_A": (*observed.nets["GOOD_A"], "U4.1"),
                "GOOD_B": (*observed.nets["GOOD_B"], "U4.3"),
                "RAIL_D": ("U4.2",),
            },
        }
    )


def independent_roots_data() -> dict[str, Any]:
    data = join_deadline_data()
    root = dict(data["stages"][0])
    root["id"] = "rail-e"
    for role, pin, net in (
        ("output", "2", "RAIL_E"),
        ("power_good", "3", "GOOD_E"),
        ("enable", "1", "CONTROL_E"),
    ):
        root[role] = {
            **root[role],
            "reference": "U5",
            "pin": f"U5.{pin}",
            "part_id": "SYNTH-REG-E",
            "net": net,
        }
    data["stages"] = (*data["stages"], root)
    data["dependencies"][2].update(predecessor_stage="rail-e", signal_net="GOOD_E")
    data["stages"][3]["enable"]["net"] = "GOOD_E"
    data["join_deadlines"][0]["origins"] = {
        "event": "Synthetic system power-on",
        "basis": "Reviewed root enable delays",
        "offsets": (
            {"path_id": "startup", "earliest_ms": 0, "latest_ms": 0.1},
            {"path_id": "alternate", "earliest_ms": 0.2, "latest_ms": 0.4},
        ),
    }
    return data
