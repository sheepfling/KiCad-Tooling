"""CLI/MCP parity for bounded capacitor resistor bypass checks."""

import asyncio

import pytest

from kicad_tooling.hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
from tests.test_component_voltage_ratings import requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


@pytest.mark.parametrize("kind", ("charge", "discharge"))
def test_bypass_matches_cli_and_mcp(parity, kind):

    async def run():
        parity.configured()
        for limit, expected in ((0.1, "PASS"), (0.2, "FAIL"), (0.2, "NOT_RUN")):
            if kind == "charge":
                observed = charge_path_netlist()
                envelope = charge_envelope().model_copy(update={"resistor": charge_resistor()})
                endpoints = ("SOURCE", "VINPUT")
                field = "rc_charge"
                suffix = "rc-charge-bypass"
            else:
                observed = discharge_path_netlist()
                envelope = discharge_envelope().model_copy(
                    update={"resistor": discharge_resistor()}
                )
                endpoints = ("VINPUT", "GND")
                field = "discharge_time"
                suffix = "discharge-bypass"
            nets = dict(observed.nets)
            nets[endpoints[0]] += ("R2.1",)
            if expected != "NOT_RUN":
                nets[endpoints[1]] += ("R2.2",)
            observed = observed.model_copy(
                update={
                    "components": {
                        **observed.components,
                        "R2": ComponentContract(value="0.2", footprint="Synthetic:R"),
                    },
                    "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
                    "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "2")},
                    "nets": nets,
                }
            )
            envelope = envelope.model_copy(
                update={
                    "bypass": CapacitorResistiveBypass(
                        maximum_resistance_ohm=limit, basis="Synthetic"
                    )
                }
            )
            spec = requirement()
            entry = spec.requirements[0].model_copy(update={field: envelope})
            parity.install_netlist_contract(
                observed,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"{kind}-bypass-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert next(c for c in report.checks if c.id.endswith("/" + suffix)).status == expected
            if expected == "NOT_RUN":
                duration = "rc-charge-time" if kind == "charge" else "discharge-time"
                assert (
                    next(c for c in report.checks if c.id.endswith("/" + duration)).status
                    == "NOT_APPLICABLE"
                )

    asyncio.run(run())


@pytest.mark.parametrize("kind", ("charge", "discharge"))
def test_parallel_bypass_matches_cli_and_mcp(parity, kind: str) -> None:
    from tests.test_capacitor_parallel_bypass import parallel_fixture

    async def run() -> None:
        parity.configured()
        for enabled, expected in ((False, "PASS"), (True, "FAIL")):
            if kind == "discharge":
                observed = parallel_fixture()
                envelope = discharge_envelope().model_copy(
                    update={"resistor": discharge_resistor()}
                )
                field, suffix = "discharge_time", "discharge-bypass"
            else:
                observed = charge_path_netlist()
                observed = observed.model_copy(
                    update={
                        "components": {
                            **observed.components,
                            "R2": ComponentContract(value="1.5", footprint="Synthetic:R"),
                            "R3": ComponentContract(value="1.5", footprint="Synthetic:R"),
                        },
                        "component_symbols": {
                            **observed.component_symbols,
                            "R2": "Device:R",
                            "R3": "Device:R",
                        },
                        "component_pin_numbers": {
                            **observed.component_pin_numbers,
                            "R2": ("1", "2"),
                            "R3": ("1", "2"),
                        },
                        "nets": {
                            **observed.nets,
                            "SOURCE": (*observed.nets["SOURCE"], "R2.1", "R3.1"),
                            "VINPUT": (*observed.nets["VINPUT"], "R2.2", "R3.2"),
                        },
                    }
                )
                envelope = charge_envelope().model_copy(update={"resistor": charge_resistor()})
                field, suffix = "rc_charge", "rc-charge-bypass"
            envelope = envelope.model_copy(
                update={
                    "bypass": CapacitorResistiveBypass(
                        maximum_resistance_ohm=1,
                        basis="Synthetic limit",
                        include_parallel_direct=enabled,
                    )
                }
            )
            spec = requirement()
            entry = spec.requirements[0].model_copy(update={field: envelope})
            parity.install_netlist_contract(
                observed,
                {"component_voltage_ratings": spec.model_copy(update={"requirements": (entry,)})},
            )
            report, _, code = await parity.analyze_electrical(f"{kind}-parallel-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(item for item in report.checks if item.id.endswith("/" + suffix)).status
                == expected
            )

    asyncio.run(run())
