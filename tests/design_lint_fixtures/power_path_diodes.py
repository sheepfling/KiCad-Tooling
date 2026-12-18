"""Synthetic mapped diode path and matching native evidence."""

from kicad_tooling.hwrepo.power_path_models import PowerPathElementRequirement
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist


def diode_case(role: str = "anode"):
    mapping = power_path_map()
    path = mapping.paths[0]
    element = PowerPathElementRequirement.model_validate(
        {
            **path.elements[0].model_dump(),
            "symbol": "Device:D",
            "entry_diode_role": role,
        }
    )
    mapping = mapping.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    observed = power_path_netlist()
    observed = observed.model_copy(
        update={
            "component_symbols": {**observed.component_symbols, "FB1": "Device:D"},
            "pin_functions": {"FB1.1": "A", "FB1.2": "K"},
        }
    )
    return mapping, observed
