"""Focused checks for the authored maps used by native power-path fixtures."""

from __future__ import annotations

import pytest

from kicad_tooling.ci_hosted_power_path_requirements import power_path_requirement_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def test_native_power_path_fixture_map_requires_the_series_component() -> None:
    path_map = power_path_requirement_map()

    assert path_map.basis == "Synthetic reviewed source-to-load requirement"
    assert len(path_map.paths) == 1
    path = path_map.paths[0]
    assert (path.start.net, path.end.net) == ("VIN", "VLOAD")
    assert tuple(element.reference for element in path.elements) == ("FB1",)


def test_native_diode_direction_checks_use_authored_forward_role() -> None:
    from kicad_tooling.ci_hosted_power_path_diode import check_native_diode_direction
    from tests.design_lint_fixtures.power_paths import power_path_netlist

    observed = power_path_netlist()
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "D1": observed.components["FB1"]},
            "component_symbols": {**observed.component_symbols, "D1": "Device:D"},
            "component_pin_numbers": {**observed.component_pin_numbers, "D1": ("1", "2")},
            "pin_functions": {"D1.1": "K", "D1.2": "A"},
        }
    )
    check_native_diode_direction("diode-control", observed)
    check_native_diode_direction("diode-reverse-fault", observed)
