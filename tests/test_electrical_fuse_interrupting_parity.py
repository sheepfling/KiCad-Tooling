"""CLI/MCP parity for reviewed fuse breaking capacity."""

import asyncio

import pytest

from kicad_tooling.hwrepo.fuse_interrupting_models import (
    FuseDcCircuitParameters,
    FuseDcFaultCurrentBasis,
    FuseDcTimeConstantScope,
)
from kicad_tooling.hwrepo.fuse_startup_models import (
    FuseStartupCurrentEnvelope,
    FuseStartupRecoveryScope,
)
from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec
from tests.test_fuse_startup import startup

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_fuse_interrupting_parity(parity):
    async def run():
        parity.configured()
        for current, expected in ((500, "PASS"), (501, "FAIL")):
            rating = fuse_rating().model_copy(update={"prospective_fault_current_a": current})
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(
                f"fuse-interrupting-{expected.lower()}"
            )
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-interrupting-current")).status
                == expected
            )
        for constant, expected in ((0.005, "PASS"), (0.006, "FAIL")):
            rating = fuse_rating().model_copy(
                update={
                    "dc_time_constant": FuseDcTimeConstantScope(
                        maximum_circuit_time_constant_s=constant,
                        rated_maximum_time_constant_s=0.005,
                        basis="Synthetic reviewed DC time constant",
                        circuit_parameters=FuseDcCircuitParameters(
                            maximum_inductance_h=constant * 2,
                            minimum_resistance_ohm=2,
                            basis="Synthetic loop bounds",
                        ),
                    )
                }
            )
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-time-constant-{constant}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-dc-time-constant")).status
                == expected
            )
            calculated = next(
                c for c in report.checks if c.id.endswith("/fuse-dc-time-constant-calculation")
            )
            assert calculated.status == "PASS"
        for current, expected in ((30, "PASS"), (31, "FAIL")):
            pulse = startup().model_copy(
                update={
                    "current_envelope": FuseStartupCurrentEnvelope(
                        maximum_current_a=current,
                        maximum_duration_s=0.01,
                        basis="Synthetic startup current",
                    )
                }
            )
            rating = fuse_rating().model_copy(update={"startup": pulse})
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-startup-envelope-{current}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-startup-envelope")).status
                == expected
            )
        for period, expected in ((0.11, "PASS"), (0.1, "FAIL")):
            pulse = startup().model_copy(
                update={
                    "recovery_scope": FuseStartupRecoveryScope(
                        minimum_operating_period_s=period,
                        rated_minimum_recovery_period_s=0.1,
                        basis="Synthetic recovery off-time",
                    )
                }
            )
            rating = fuse_rating().model_copy(update={"startup": pulse})
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-recovery-{period}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-startup-recovery")).status
                == expected
            )
        for resistance, expected in ((0.048, "PASS"), (0.04, "FAIL")):
            rating = fuse_rating().model_copy(
                update={
                    "dc_fault_current_basis": FuseDcFaultCurrentBasis(
                        maximum_source_voltage_v=24,
                        minimum_fault_loop_resistance_ohm=resistance,
                        basis="Synthetic resistive DC source",
                    )
                }
            )
            parity.install_netlist_contract(
                fuse_netlist(), {"component_power_ratings": fuse_spec(rating)}
            )
            report, _, code = await parity.analyze_electrical(f"fuse-fault-bound-{resistance}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(
                    c for c in report.checks if c.id.endswith("/fuse-dc-fault-current-bound")
                ).status
                == expected
            )

    asyncio.run(run())
