"""Preserve resistance precision in mapped RC decisions."""

import pytest

from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from kicad_tooling.hwrepo.resistor_paths import resistance_decimal_ohms
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize(
    ("value", "expected"),
    (("1k", "COMPLETE"), ("1.00000000000000001k", "OUT_OF_RANGE")),
)
def test_resistance_bound_compares_before_float_rounding(value: str, expected: str) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={"minimum_nominal_resistance_ohms": 1000, "maximum_nominal_resistance_ohms": 1000}
    )
    report = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}),
        rc_filter_netlist(resistor_value=value),
        netlist_sha256="a" * 64,
    )
    assert report.entries[0].status == expected
    assert report.entries[0].resistance_ohms == 1000


def test_resistance_parser_rejects_oversized_values() -> None:
    assert resistance_decimal_ohms("1" * 129) is None


@pytest.mark.parametrize(
    ("value", "expected"),
    (("1k", "OUT_OF_RANGE"), ("1.0000000000000002k", "COMPLETE")),
)
def test_cutoff_uses_exact_resistance(value: str, expected: str) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(update={"maximum_target_corner_hz": 1591.5494309189532})
    report = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}),
        rc_filter_netlist(resistor_value=value),
        netlist_sha256="a" * 64,
    )
    assert report.entries[0].status == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    (("100nF", "COMPLETE"), ("100." + "0" * 65 + "1nF", "OUT_OF_RANGE")),
)
def test_capacitance_bound_retains_native_digits(value: str, expected: str) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "minimum_nominal_capacitance_pf": 100000,
            "maximum_nominal_capacitance_pf": 100000,
        }
    )
    (entry,) = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}),
        rc_filter_netlist(capacitor_value=value),
        "a" * 64,
    ).entries
    assert entry.status == expected
    assert entry.capacitance_pf == 100000
