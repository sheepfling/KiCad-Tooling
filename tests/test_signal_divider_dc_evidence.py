"""Loaded divider results must agree with retained source and resistance evidence."""

import pytest

from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerDrivingResistance,
    SignalDividerInputCurrent,
    SignalDividerSourceResistance,
)
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


def test_loaded_dc_replay_rejects_altered_results_and_limits() -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 1))
    divider = mapping.dividers[0].model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "input_current": SignalDividerInputCurrent(
                minimum_a=-1e-6, maximum_a=1e-6, basis="Synthetic load"
            ),
            "driving_resistance": SignalDividerDrivingResistance(
                maximum_ohms=30000, basis="Synthetic limit"
            ),
        }
    )
    entry = scan_signal_divider_map(
        mapping.model_copy(update={"dividers": (divider,)}), signal_divider_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == "COMPLETE"
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    assert entry.driving_resistance is not None
    for changes in (
        {"calculated_loaded_input_minimum_v": 0},
        {"calculated_loaded_input_maximum_v": 0},
        {"calculated_driving_resistance_maximum_ohms": 1},
        {"dc_resistor_order": None},
        {"source_maximum_v": 12},
        {"driving_resistance": {**entry.driving_resistance.model_dump(), "maximum_ohms": 1}},
    ):
        with pytest.raises(ValueError, match="match retained resistance and source evidence"):
            type(entry).model_validate({**entry.model_dump(), **changes})


def test_ideal_resistors_remain_supported_for_loaded_dc() -> None:
    mapping = signal_divider_map()
    divider = mapping.dividers[0].model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            )
        }
    )
    entry = scan_signal_divider_map(
        mapping.model_copy(update={"dividers": (divider,)}), signal_divider_netlist(), "a" * 64
    ).entries[0]
    assert entry.calculated_loaded_input_minimum_v is not None
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry


@pytest.mark.parametrize("tolerances", [None, (1, 2)])
def test_nominal_and_tolerance_results_are_replayed(tolerances: tuple[float, float] | None) -> None:
    entry = scan_signal_divider_map(
        signal_divider_map(tolerance_percents=tolerances), signal_divider_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == "COMPLETE"
    for field in ("calculated_input_minimum_v", "calculated_input_maximum_v"):
        with pytest.raises(ValueError, match="match retained resistance and source evidence"):
            type(entry).model_validate({**entry.model_dump(), field: 0})
    if tolerances is not None:
        with pytest.raises(ValueError, match="match retained resistance and source evidence"):
            type(entry).model_validate(
                {**entry.model_dump(), "calculated_tolerance_input_maximum_v": 0}
            )


def test_complete_report_requires_paired_nominal_and_tolerance_results() -> None:
    entry = scan_signal_divider_map(
        signal_divider_map(tolerance_percents=(1, 1)), signal_divider_netlist(), "a" * 64
    ).entries[0]
    with pytest.raises(ValueError, match="nominal voltage bounds"):
        type(entry).model_validate({**entry.model_dump(), "calculated_input_maximum_v": None})
    with pytest.raises(ValueError, match="tolerance coverage requires"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "calculated_tolerance_input_minimum_v": None,
                "calculated_tolerance_input_maximum_v": None,
            }
        )
