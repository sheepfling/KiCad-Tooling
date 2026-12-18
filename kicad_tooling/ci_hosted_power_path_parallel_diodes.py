"""Exercise the parallel-diode screen on a native-export-derived mutation."""

from .hwrepo.netlist_contract_models import NetlistContract
from .hwrepo.power_path_models import PowerPathElementRequirement, PowerPathMap
from .hwrepo.power_path_parallel_diodes import parallel_diode_issues


def check_native_parallel_diode(mapping: PowerPathMap, observed: NetlistContract) -> None:
    """Compare matching and parallel-branch controls derived from a native export."""
    path = mapping.paths[0]
    diode = PowerPathElementRequirement(
        reference="D1",
        symbol="Device:D",
        footprint="Synthetic:Diode",
        side_a_pin="D1.2",
        side_b_pin="D1.1",
        side_a_net="VIN",
        side_b_net="VLOAD",
        entry_diode_role="anode",
    )
    mapped = path.model_copy(update={"elements": (diode,), "review_parallel_diodes": True})
    if parallel_diode_issues(mapped, observed):
        raise ValueError("Native diode path control differs")
    component = observed.components["D1"]
    mutated = observed.model_copy(
        update={
            "components": {**observed.components, "D2": component},
            "component_symbols": {**observed.component_symbols, "D2": "Device:D"},
            "component_pin_numbers": {**observed.component_pin_numbers, "D2": ("1", "2")},
            "pin_functions": {**observed.pin_functions, "D2.1": "K", "D2.2": "A"},
            "nets": {
                **observed.nets,
                "VIN": (*observed.nets["VIN"], "D2.2"),
                "VLOAD": (*observed.nets["VLOAD"], "D2.1"),
            },
        }
    )
    findings = parallel_diode_issues(mapped, mutated)
    if len(findings) != 1 or "parallels D1" not in findings[0]:
        raise ValueError("Native-derived parallel diode mutation was not detected")

    reverse_path = mapped.model_copy(
        update={"review_parallel_diodes": False, "review_reverse_diode_bypass": True}
    )
    reverse_nets = dict(mutated.nets)
    reverse_nets["VIN"] = tuple(pin for pin in reverse_nets["VIN"] if pin != "D2.2") + ("D2.1",)
    reverse_nets["VLOAD"] = tuple(pin for pin in reverse_nets["VLOAD"] if pin != "D2.1") + ("D2.2",)
    reverse = mutated.model_copy(update={"nets": reverse_nets})
    findings = parallel_diode_issues(reverse_path, reverse)
    if len(findings) != 1 or "reverse-blocking bypass" not in findings[0]:
        raise ValueError("Native-derived reverse diode mutation was not detected")
