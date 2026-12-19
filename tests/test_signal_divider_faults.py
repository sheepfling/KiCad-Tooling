"""Synthetic single-resistor fault screening and evidence replay."""

from fractions import Fraction

import pytest

from kicad_tooling.hwrepo.signal_divider_faults import (
    SignalDividerFaultLimits,
    divider_single_fault_bounds,
)
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerInputCurrent,
    SignalDividerSourceResistance,
)
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


def test_single_fault_bounds_include_signed_load_and_source() -> None:
    bounds = divider_single_fault_bounds((10, 20), 1000, 1000, (0, 0), (100, 100), (-0.001, 0.002))
    assert bounds["upper_open"] == (Fraction(-2), Fraction(1))
    assert bounds["lower_short"] == (0, 0)
    assert bounds["lower_open"] == (Fraction("7.8"), Fraction("21.1"))
    assert bounds["upper_short"] == (
        Fraction("9.8") / Fraction("1.1"),
        Fraction("20.1") / Fraction("1.1"),
    )


@pytest.mark.parametrize(("low", "high", "status"), [(-1, 25, "COMPLETE"), (0, 5, "OUT_OF_RANGE")])
def test_fault_window_and_replay(low: float, high: float, status: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    divider = mapping.dividers[0].model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "input_current": SignalDividerInputCurrent(
                minimum_a=0, maximum_a=1e-8, basis="Synthetic load"
            ),
            "fault_limits": SignalDividerFaultLimits(
                minimum_input_v=low, maximum_input_v=high, basis="Synthetic fault limits"
            ),
        }
    )
    entry = scan_signal_divider_map(
        mapping.model_copy(update={"dividers": (divider,)}), signal_divider_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == status
    assert tuple(result.fault for result in entry.fault_results) == (
        "upper_open",
        "upper_short",
        "lower_open",
        "lower_short",
    )
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    for changes in (
        {"fault_results": entry.fault_results[:-1]},
        {"fault_results": (), "status": "COMPLETE"},
        {"fault_results": tuple(reversed(entry.fault_results))},
    ):
        with pytest.raises(ValueError):
            type(entry).model_validate({**entry.model_dump(), **changes})


def test_fault_window_requires_reviewed_source_and_tolerances() -> None:
    divider = signal_divider_map().dividers[0]
    with pytest.raises(ValueError, match="source resistance and both tolerances"):
        type(divider).model_validate(
            {
                **divider.model_dump(),
                "fault_limits": {"minimum_input_v": 0, "maximum_input_v": 5, "basis": "Synthetic"},
            }
        )
