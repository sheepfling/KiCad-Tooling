"""Synthetic source-to-load maps for hosted power-path fixture cases."""

from __future__ import annotations

from .hwrepo.netlist_contract_models import NetlistContract
from .hwrepo.power_path_models import (
    PowerPathElementRequirement,
    PowerPathEndpointRequirement,
    PowerPathMap,
    PowerPathRequirement,
)
from .hwrepo.power_paths import power_path_mismatches


def power_path_requirement_map() -> PowerPathMap:
    path_map = PowerPathMap(
        basis="Synthetic reviewed source-to-load requirement",
        paths=(
            PowerPathRequirement(
                id="source-through-bead-to-load",
                basis="Synthetic schematic requires the fitted ferrite bead in the path",
                start=PowerPathEndpointRequirement(
                    reference="U1",
                    pin="U1.1",
                    symbol="Synthetic:PowerSource",
                    footprint="Synthetic:PowerSource",
                    value="Synthetic source",
                    net="VIN",
                ),
                end=PowerPathEndpointRequirement(
                    reference="U2",
                    pin="U2.1",
                    symbol="Synthetic:PowerLoad",
                    footprint="Synthetic:PowerLoad",
                    value="Synthetic load",
                    net="VLOAD",
                ),
                elements=(
                    PowerPathElementRequirement(
                        reference="FB1",
                        symbol="Device:FerriteBead",
                        footprint="Synthetic:0603",
                        value="Ferrite bead",
                        side_a_electrical_type="passive",
                        side_b_electrical_type="passive",
                        side_a_pin="FB1.1",
                        side_b_pin="FB1.2",
                        side_a_net="VIN",
                        side_b_net="VLOAD",
                    ),
                ),
            ),
        ),
    )

    return path_map


def check_native_forbidden_bridge(path_map: PowerPathMap, observed: NetlistContract) -> None:
    """Check the exported control and a synthetic post-export bridge mutation."""
    path = path_map.paths[0]
    mapped = path_map.model_copy(
        update={"paths": (path.model_copy(update={"forbidden_bypass_references": ("C1",)}),)}
    )
    if power_path_mismatches(mapped, observed):
        raise ValueError("Native power-path non-bridging control differs")
    nets = dict(observed.nets)
    if "C1.2" not in nets.get("GND", ()):
        raise ValueError("Native power-path capacitor return evidence differs")
    nets["GND"] = tuple(pin for pin in nets["GND"] if pin != "C1.2")
    nets["VIN"] = (*nets["VIN"], "C1.2")
    faults = power_path_mismatches(mapped, observed.model_copy(update={"nets": nets}))
    if len(faults) != 1 or faults[0].issues != (
        "C1 bridges VIN and VLOAD; the mapped series path is bypassed",
    ):
        raise ValueError("Synthetic post-export forbidden bridge evidence differs")


def check_native_resistive_bridge(path_map: PowerPathMap, observed: NetlistContract) -> None:
    """Exercise opt-in recognition using an explicit post-export synthetic mutation."""
    path = path_map.paths[0].model_copy(update={"review_low_resistance_bypass": True})
    mapped = path_map.model_copy(update={"paths": (path,)})
    if power_path_mismatches(mapped, observed):
        raise ValueError("Native power-path resistive control differs")
    nets = dict(observed.nets)
    if "C1.2" not in nets.get("GND", ()):
        raise ValueError("Native power-path capacitor return evidence differs")
    nets["GND"] = tuple(pin for pin in nets["GND"] if pin != "C1.2")
    nets["VIN"] = (*nets["VIN"], "C1.2")
    resistor = observed.components["C1"].model_copy(update={"value": "0R"})
    mutated = observed.model_copy(
        update={
            "nets": nets,
            "components": {**observed.components, "C1": resistor},
            "component_symbols": {**observed.component_symbols, "C1": "Device:R"},
        }
    )
    faults = power_path_mismatches(mapped, mutated)
    if len(faults) != 1 or not any("C1 is a 0 ohm resistor" in issue for issue in faults[0].issues):
        raise ValueError("Synthetic post-export resistive bridge evidence differs")


def check_native_resistive_chain(path_map: PowerPathMap, observed: NetlistContract) -> None:
    """Check bounded chain recognition on a synthetic mutation of native evidence."""
    path = path_map.paths[0].model_copy(
        update={
            "review_low_resistance_bypass": True,
            "low_resistance_bypass_max_parts": 2,
        }
    )
    mapped = path_map.model_copy(update={"paths": (path,)})
    nets = dict(observed.nets)
    if "C1.2" not in nets.get("GND", ()):
        raise ValueError("Native power-path capacitor return evidence differs")
    nets["GND"] = tuple(pin for pin in nets["GND"] if pin != "C1.2")
    nets["MID"] = ("C1.2", "R10.1")
    nets["VIN"] = (*nets["VIN"], "R10.2")
    resistor = observed.components["C1"].model_copy(update={"value": "0R5"})
    mutated = observed.model_copy(
        update={
            "nets": nets,
            "components": {**observed.components, "C1": resistor, "R10": resistor},
            "component_symbols": {
                **observed.component_symbols,
                "C1": "Device:R",
                "R10": "Device:R",
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "R10": ("1", "2")},
        }
    )
    faults = power_path_mismatches(mapped, mutated)
    if len(faults) != 1 or not any(
        "C1 → R10 is a 1 ohm resistor chain" in issue
        or "R10 → C1 is a 1 ohm resistor chain" in issue
        for issue in faults[0].issues
    ):
        raise ValueError("Synthetic post-export resistive chain evidence differs")
