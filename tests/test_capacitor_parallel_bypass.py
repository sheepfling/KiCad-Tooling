"""Direct parallel resistor bridges can cross a reviewed bypass threshold."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_resistive_bypass import capacitor_resistive_bypass_check
from kicad_tooling.hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from kicad_tooling.hwrepo.resistor_parallel_paths import direct_parallel_resistance
from tests.test_capacitor_discharge_path import discharge_path_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def parallel_fixture():
    observed = discharge_path_netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R2": ComponentContract(value="1.5", footprint="Synthetic:R"),
                "R3": ComponentContract(value="1.5", footprint="Synthetic:R"),
            },
            "component_symbols": {**observed.component_symbols, "R2": "Device:R", "R3": "Device:R"},
            "component_pin_numbers": {
                **observed.component_pin_numbers,
                "R2": ("1", "2"),
                "R3": ("1", "2"),
            },
            "nets": {
                "VINPUT": ("C1.1", "R1.1", "R2.1", "R3.1"),
                "GND": ("C1.2", "R1.2", "R2.2", "R3.2"),
            },
        }
    )


@pytest.mark.parametrize(
    ("dnp", "value", "expected"),
    [
        ((), "1.5", "FAIL"),
        (("R3",), "1.5", "PASS"),
        ((), "unknown", "NOT_RUN"),
    ],
)
def test_direct_parallel_screen(dnp: tuple[str, ...], value: str, expected: str) -> None:
    observed = parallel_fixture()
    observed = observed.model_copy(
        update={
            "dnp_components": dnp,
            "components": {
                **observed.components,
                "R3": observed.components["R3"].model_copy(update={"value": value}),
            },
        }
    )
    screen = CapacitorResistiveBypass(
        maximum_resistance_ohm=1, basis="Synthetic limit", include_parallel_direct=True
    )
    check = capacitor_resistive_bypass_check(
        observed, "synthetic", "bypass", ("VINPUT", "GND"), screen, frozenset({"R1", "C1"}), True
    )
    assert check.status == expected


def test_direct_parallel_exact_and_scope() -> None:
    equivalent, refs, uncertain = direct_parallel_resistance(
        parallel_fixture(), ("VINPUT", "GND"), frozenset({"R1", "C1"})
    )
    assert (equivalent, refs, uncertain) == (Fraction(3, 4), ("R2", "R3"), ())
    with pytest.raises(ValidationError, match="maximum_parts=1"):
        CapacitorResistiveBypass(
            maximum_parts=2,
            maximum_resistance_ohm=1,
            basis="Synthetic",
            include_parallel_direct=True,
        )


def test_default_parallel_option_preserves_legacy_serialization() -> None:
    screen = CapacitorResistiveBypass(maximum_resistance_ohm=1, basis="Synthetic")
    assert "include_parallel_direct" not in screen.model_dump()
    assert (
        "include_parallel_direct"
        in screen.model_copy(update={"include_parallel_direct": True}).model_dump()
    )


def test_incomplete_direct_bridge_cannot_establish_a_pass() -> None:
    observed = parallel_fixture()
    observed = observed.model_copy(
        update={
            "dnp_components": ("R3",),
            "nets": {"VINPUT": ("C1.1", "R1.1", "R2.1"), "GND": ("C1.2", "R1.2")},
        }
    )
    screen = CapacitorResistiveBypass(
        maximum_resistance_ohm=1, basis="Synthetic", include_parallel_direct=True
    )
    check = capacitor_resistive_bypass_check(
        observed, "synthetic", "bypass", ("VINPUT", "GND"), screen, frozenset({"R1", "C1"}), True
    )
    assert check.status == "NOT_RUN"
    assert "R2" in check.detail


@pytest.mark.parametrize("contradictory", [False, True])
def test_native_open_and_contradictory_bridge_evidence(contradictory: bool) -> None:
    observed = parallel_fixture()
    if contradictory:
        observed = observed.model_copy(update={"unconnected_nets": {"open": ("R2.1",)}})
    else:
        observed = observed.model_copy(
            update={
                "nets": {"VINPUT": ("C1.1", "R1.1"), "GND": ("C1.2", "R1.2", "R2.2")},
                "unconnected_nets": {"open": ("R2.1",)},
            }
        )
    equivalent, references, uncertain = direct_parallel_resistance(
        observed, ("VINPUT", "GND"), frozenset({"R1", "C1", "R3"})
    )
    assert equivalent is None
    assert references == ()
    assert uncertain == (("R2",) if contradictory else ())


def test_extra_assigned_resistor_pin_requires_review() -> None:
    observed = parallel_fixture()
    observed = observed.model_copy(update={"nets": {**observed.nets, "OTHER": ("R2.3",)}})
    equivalent, references, uncertain = direct_parallel_resistance(
        observed, ("VINPUT", "GND"), frozenset({"R1", "C1", "R3"})
    )
    assert (equivalent, references, uncertain) == (None, (), ("R2",))


@pytest.mark.parametrize("missing", ["symbol", "component", "ambiguous_symbol"])
def test_missing_resistor_identity_cannot_establish_parallel_pass(missing: str) -> None:
    observed = parallel_fixture()
    symbols = dict(observed.component_symbols)
    components = dict(observed.components)
    if missing == "symbol":
        del symbols["R2"]
    elif missing == "component":
        del components["R2"]
    else:
        symbols["r2"] = "Device:R"
    observed = observed.model_copy(update={"component_symbols": symbols, "components": components})
    equivalent, references, uncertain = direct_parallel_resistance(
        observed, ("VINPUT", "GND"), frozenset({"R1", "C1", "R3"})
    )
    assert (equivalent, references) == (None, ())
    assert {ref.casefold() for ref in uncertain} == {"r2"}


def test_non_resistor_identity_is_not_a_resistor_bridge() -> None:
    observed = parallel_fixture()
    observed = observed.model_copy(
        update={"component_symbols": {**observed.component_symbols, "R2": "Synthetic:Switch"}}
    )
    assert direct_parallel_resistance(
        observed, ("VINPUT", "GND"), frozenset({"R1", "C1", "R3"})
    ) == (None, (), ())
