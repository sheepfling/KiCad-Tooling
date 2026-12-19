"""Mapped divider source-current limits and retained evidence."""

from fractions import Fraction

import pytest

from kicad_tooling.hwrepo.signal_divider_models import SignalDividerSourceResistance
from kicad_tooling.hwrepo.signal_divider_source_load import (
    SignalDividerSourceLoadLimits,
    divider_source_current_bounds,
)
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


def test_source_current_bounds_include_reverse_load() -> None:
    low, high = divider_source_current_bounds(
        (10, 20), 1000, 1000, (0, 0), (100, 100), (-0.001, 0.002)
    )
    assert (low, high) == (Fraction(9, 2100), Fraction(22, 2100))


@pytest.mark.parametrize(("maximum", "status"), [(0.001, "COMPLETE"), (0.00001, "OUT_OF_RANGE")])
def test_source_load_limit_and_replay(maximum: float, status: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    divider = mapping.dividers[0].model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "source_load_limits": SignalDividerSourceLoadLimits(
                minimum_a=0, maximum_a=maximum, basis="Synthetic source rating"
            ),
        }
    )
    entry = scan_signal_divider_map(
        mapping.model_copy(update={"dividers": (divider,)}), signal_divider_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == status
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValueError, match="source current must match"):
        type(entry).model_validate({**entry.model_dump(), "calculated_source_current_maximum_a": 0})


def test_source_load_requires_reviewed_bounds() -> None:
    divider = signal_divider_map().dividers[0]
    with pytest.raises(ValueError, match="source resistance and both tolerances"):
        type(divider).model_validate(
            {
                **divider.model_dump(),
                "source_load_limits": {"minimum_a": 0, "maximum_a": 1, "basis": "Synthetic"},
            }
        )
