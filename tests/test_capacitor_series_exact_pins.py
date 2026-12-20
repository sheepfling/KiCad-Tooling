"""Series topology rejects malformed native midpoint records."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import series_netlist, series_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("extra", ("bad", "C1.2A", "c1.2"))
def test_midpoint_rejects_extra_native_records(extra: str) -> None:
    source = series_netlist()
    source = source.model_copy(
        update={"nets": {**source.nets, "MID": (*source.nets["MID"], extra)}}
    )
    rows = component_voltage_rating_checks(series_spec(), source)
    assert next(row for row in rows if row.id == "capacitor-series/stack/topology").status == "FAIL"
    assert all(
        row.status == "NOT_APPLICABLE"
        for row in rows
        if row.id.startswith("capacitor-series/") and row.id.endswith("/voltage")
    )


def test_balance_terminal_number_case_is_exact() -> None:
    from tests.test_capacitor_dc_balancing import balanced_stack

    spec, source = balanced_stack()
    group = spec.series_sharing[0]
    resistor = group.dc_balancing[0]
    changed = resistor.model_copy(update={"pins": ("R1.1a", "R1.2")})
    group = group.model_copy(update={"dc_balancing": (changed, *group.dc_balancing[1:])})
    spec = spec.model_copy(update={"series_sharing": (group,)})
    source = source.model_copy(
        update={
            "component_pin_numbers": {**source.component_pin_numbers, "R1": ("1A", "2")},
            "nets": {
                net: tuple("R1.1A" if pin == "R1.1" else pin for pin in pins)
                for net, pins in source.nets.items()
            },
        }
    )
    rows = component_voltage_rating_checks(spec, source)
    assert next(row for row in rows if row.id == "capacitor-series/stack/topology").status == "FAIL"


def test_hosted_balance_identity_controls() -> None:
    from kicad_tooling.ci_hosted_capacitor_exact_pins import capacitor_balance_exact_pins
    from tests.test_capacitor_dc_balancing import balanced_stack

    spec, source = balanced_stack()
    group = spec.series_sharing[0]
    assert capacitor_balance_exact_pins(
        source, spec.requirements, group.members, group.dc_balancing
    ) == ("PASS", "FAIL")
