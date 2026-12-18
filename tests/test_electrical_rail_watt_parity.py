"""Exercise rail watt limits through CLI and MCP."""

import asyncio
import os
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from tests.contract_coach_support import fake_executable
from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.electrical_simulation_support import ISLAND
from tests.test_component_voltage_ratings import netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def watt_power(contract, limit):
    power = contract.power
    rail = power.rails[0].model_copy(
        update={
            "maximum_power_voltage_v": 5,
            "continuous_limit_w": 0.25,
            "peak_limit_w": limit,
            "power_limit_basis": "Synthetic reviewed rail envelope",
            "peak_power_duration_limit_s": 0.001,
        }
    )
    return power.model_copy(update={"rails": (rail,)})


def energy_power(contract, limit):
    power = watt_power(contract, 25)
    rail = power.rails[0].model_copy(
        update={
            "startup_excess_energy_limit_j": limit,
            "startup_excess_energy_basis": "Synthetic reviewed startup energy",
        }
    )
    return power.model_copy(update={"rails": (rail,)})


def repeated_power(contract, limit):
    power = watt_power(contract, 25)
    rail = power.rails[0].model_copy(
        update={
            "repeated_start_period_s": 1,
            "repeated_start_average_limit_w": limit,
            "repeated_start_basis": "Synthetic periodic envelope",
        }
    )
    return power.model_copy(update={"rails": (rail,)})


def window_power(contract, limit):
    power = repeated_power(contract, 100)
    rail = power.rails[0].model_copy(
        update={
            "repeated_start_energy_window_s": 2,
            "repeated_start_energy_limit_j": limit,
            "repeated_start_energy_basis": "Synthetic window allowance",
        }
    )
    return power.model_copy(update={"rails": (rail,)})


def rms_power(contract, limit):
    power = repeated_power(contract, 100)
    rail = power.rails[0].model_copy(
        update={
            "repeated_start_rms_limit_a": limit,
            "repeated_start_rms_basis": "Synthetic RMS rating",
        }
    )
    return power.model_copy(update={"rails": (rail,)})


def charge_power(contract, limit):
    power = watt_power(contract, 25)
    rail = power.rails[0].model_copy(
        update={
            "startup_excess_charge_limit_c": limit,
            "startup_excess_charge_basis": "Synthetic source charge allowance",
        }
    )
    return power.model_copy(update={"rails": (rail,)})


def duty_power(contract, limit):
    power = repeated_power(contract, 100)
    rail = power.rails[0].model_copy(
        update={
            "repeated_start_overload_duty_limit": limit,
            "repeated_start_overload_duty_basis": "Synthetic duty rating",
        }
    )
    return power.model_copy(update={"rails": (rail,)})


def test_rail_watt_parity(parity):
    binary = parity.root.parent / "watt-simulator"
    binary.mkdir()
    waveform = (
        "Title: synthetic\nFlags: real\nNo. Variables: 2\nNo. Points: 4\n"
        "Variables:\n0 time time\n1 v(out) voltage\nValues:\n"
        "0 0\n0\n1 0.001\n4.9\n2 0.004\n4.95\n3 0.005\n5\n"
    )
    fake_executable(
        binary / "ngspice",
        (
            "from pathlib import Path\nimport sys\n"
            "if sys.argv[1:] == ['--version']:\n    print('ngspice-47')\n"
            "else:\n"
            + f"    Path('waveforms.raw').write_text({waveform!r})\n"
            + "    print('check0 = 4.95' if Path.cwd().name == 'startup' else "
            "'check0 = 0.05\\ncheck1 = 0.25\\ncheck2 = 4.95')\n"
        ),
    )

    async def run():
        parity.configured(simulation=True)
        contract = read_model(
            parity.root / ISLAND / "tests/electrical.json", ElectricalAnalysisContract
        )
        for limit, expected in ((25, "PASS"), (24.99, "FAIL")):
            parity.install_netlist_contract(netlist(), {"power": watt_power(contract, limit)})
            report, _, code = await parity.analyze_electrical(f"rail-watts-{limit}")
            assert code == (0 if expected == "PASS" else 1), [
                (c.id, c.status, c.detail)
                for c in report.checks
                if c.status not in {"PASS", "NOT_APPLICABLE"}
            ]
            assert (
                next(c for c in report.checks if c.id == "power/supply/peak-watt-limit").status
                == expected
            )
        power = watt_power(contract, 25)
        rail = power.rails[0].model_copy(update={"peak_power_duration_limit_s": 0.0009})
        parity.install_netlist_contract(
            netlist(), {"power": power.model_copy(update={"rails": (rail,)})}
        )
        report, _, code = await parity.analyze_electrical("rail-watt-duration")
        assert code == 1
        assert (
            next(c for c in report.checks if c.id == "power/supply/watt-overload-duration").status
            == "FAIL"
        )
        for limit, expected in ((1, "PASS"), (0.000000001, "FAIL")):
            parity.install_netlist_contract(netlist(), {"power": energy_power(contract, limit)})
            report, _, code = await parity.analyze_electrical(f"rail-energy-{limit}")
            assert (
                next(
                    c for c in report.checks if c.id == "power/supply/startup-excess-energy"
                ).status
                == expected
            )
            assert code == (0 if expected == "PASS" else 1)
        power = watt_power(contract, 25)
        overloaded = power.rails[0].model_copy(update={"continuous_limit_a": 0.001})
        parity.install_netlist_contract(
            netlist(), {"power": power.model_copy(update={"rails": (overloaded,)})}
        )
        report, _, code = await parity.analyze_electrical("rail-unbounded-duration")
        check = next(c for c in report.checks if c.id == "power/supply/startup-duration")
        assert code == 1 and check.status == "FAIL" and check.observed is None
        for limit, expected in ((100, "PASS"), (0.000000001, "FAIL")):
            parity.install_netlist_contract(netlist(), {"power": repeated_power(contract, limit)})
            report, _, code = await parity.analyze_electrical(f"rail-repeated-{limit}")
            check = next(
                c for c in report.checks if c.id == "power/supply/repeated-start-average-power"
            )
            assert check.status == expected
            assert code == (0 if expected == "PASS" else 1)
        for limit, expected in ((100, "PASS"), (0.000000001, "FAIL")):
            parity.install_netlist_contract(netlist(), {"power": window_power(contract, limit)})
            report, _, code = await parity.analyze_electrical(f"rail-window-{limit}")
            check = next(
                c for c in report.checks if c.id == "power/supply/repeated-start-excess-energy"
            )
            assert check.status == expected
            assert code == (0 if expected == "PASS" else 1)
        for limit, expected in ((100, "PASS"), (0.001, "FAIL")):
            parity.install_netlist_contract(netlist(), {"power": rms_power(contract, limit)})
            report, _, code = await parity.analyze_electrical(f"rail-rms-{limit}")
            check = next(
                c for c in report.checks if c.id == "power/supply/repeated-start-rms-current"
            )
            assert check.status == expected
            assert code == (0 if expected == "PASS" else 1)
        for limit, expected in ((100, "PASS"), (0.000000001, "FAIL")):
            parity.install_netlist_contract(netlist(), {"power": charge_power(contract, limit)})
            report, _, code = await parity.analyze_electrical(f"rail-charge-{limit}")
            check = next(c for c in report.checks if c.id == "power/supply/startup-excess-charge")
            assert check.status == expected
            assert code == (0 if expected == "PASS" else 1)
        for limit, expected in ((1, "PASS"), (0.000000001, "FAIL")):
            parity.install_netlist_contract(netlist(), {"power": duty_power(contract, limit)})
            report, _, code = await parity.analyze_electrical(f"rail-duty-{limit}")
            check = next(
                c for c in report.checks if c.id == "power/supply/repeated-start-overload-duty"
            )
            assert check.status == expected
            assert code == (0 if expected == "PASS" else 1)

    with patch.dict(os.environ, {"PATH": str(binary) + os.pathsep + os.environ.get("PATH", "")}):
        asyncio.run(run())
