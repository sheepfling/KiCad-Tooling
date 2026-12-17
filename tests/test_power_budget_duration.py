"""Only current excess contributes to the startup duration envelope."""

import pytest

from kicad_tooling.hwrepo.electrical import power_budget_checks
from kicad_tooling.hwrepo.electrical_simulation_models import PowerAnalysis, PowerLoad, PowerRail

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


def _analysis(rail):
    return PowerAnalysis.model_construct(rails=(rail,), startup=(), steady_state=())


def test_steady_load_duration_does_not_extend_peak():
    rail = PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=5,
        continuous_limit_a=2,
        peak_limit_a=5,
        peak_duration_limit_s=0.01,
        loads=(
            PowerLoad(
                id="pulse", basis="Synthetic pulse", steady_a=0.5, startup_a=3, startup_s=0.005
            ),
            PowerLoad(
                id="steady", basis="Synthetic steady load", steady_a=1, startup_a=1, startup_s=2
            ),
        ),
    )
    results = power_budget_checks(_analysis(rail))
    duration = next(check for check in results if check.id.endswith("startup-duration"))
    assert duration.status == "PASS"
    assert duration.observed == 0.005


def test_longer_excess_still_fails_duration():
    rail = PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=5,
        continuous_limit_a=1,
        peak_limit_a=5,
        peak_duration_limit_s=0.01,
        loads=(
            PowerLoad(
                id="pulse", basis="Synthetic pulse", steady_a=0.5, startup_a=3, startup_s=0.02
            ),
        ),
    )
    results = power_budget_checks(_analysis(rail))
    assert (
        next(check for check in results if check.id.endswith("startup-duration")).status == "FAIL"
    )


def test_duration_ends_when_remaining_tail_is_within_continuous_limit():
    rail = PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=5,
        continuous_limit_a=2,
        peak_limit_a=6,
        peak_duration_limit_s=0.01,
        loads=(
            PowerLoad(
                id="short", basis="Synthetic short", steady_a=0.5, startup_a=3, startup_s=0.005
            ),
            PowerLoad(id="tail", basis="Synthetic tail", steady_a=0.5, startup_a=1, startup_s=1),
        ),
    )
    duration = next(
        check
        for check in power_budget_checks(_analysis(rail))
        if check.id.endswith("startup-duration")
    )
    assert duration.status == "PASS"
    assert duration.observed == 0.005


def test_tail_above_limit_retains_long_duration():
    rail = PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=5,
        continuous_limit_a=2,
        peak_limit_a=6,
        peak_duration_limit_s=0.01,
        loads=(
            PowerLoad(
                id="short", basis="Synthetic short", steady_a=0.5, startup_a=3, startup_s=0.005
            ),
            PowerLoad(id="tail", basis="Synthetic tail", steady_a=0.5, startup_a=2, startup_s=1),
        ),
    )
    duration = next(
        check
        for check in power_budget_checks(_analysis(rail))
        if check.id.endswith("startup-duration")
    )
    assert duration.status == "FAIL"
    assert duration.observed == 1


def test_decimal_boundary_does_not_extend_overload():
    rail = PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=5,
        continuous_limit_a=0.3,
        peak_limit_a=1,
        peak_duration_limit_s=0.01,
        loads=(
            PowerLoad(
                id="short", basis="Synthetic short", steady_a=0, startup_a=0.5, startup_s=0.001
            ),
            PowerLoad(id="tail", basis="Synthetic tail", steady_a=0.1, startup_a=0.2, startup_s=1),
            PowerLoad(
                id="steady", basis="Synthetic steady", steady_a=0.1, startup_a=0.1, startup_s=0
            ),
        ),
    )
    duration = next(
        check
        for check in power_budget_checks(_analysis(rail))
        if check.id.endswith("startup-duration")
    )
    assert duration.observed == 0.001


def test_current_limits_use_decimal_sums():
    rail = PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=5,
        continuous_limit_a=0.3,
        peak_limit_a=0.3,
        peak_duration_limit_s=0.01,
        loads=(
            PowerLoad(id="a", basis="Synthetic load", steady_a=0.1, startup_a=0.1, startup_s=0),
            PowerLoad(id="b", basis="Synthetic load", steady_a=0.2, startup_a=0.2, startup_s=0),
        ),
    )
    checks = {check.id.rsplit("/", 1)[-1]: check for check in power_budget_checks(_analysis(rail))}
    assert checks["steady-current"].status == "PASS"
    assert checks["startup-current"].status == "PASS"
    assert checks["steady-power"].observed == 1.5


def test_current_above_decimal_limit_fails():
    rail = PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=5,
        continuous_limit_a=0.3,
        peak_limit_a=0.3,
        peak_duration_limit_s=0.01,
        loads=(
            PowerLoad(id="a", basis="Synthetic load", steady_a=0.1, startup_a=0.1, startup_s=0),
            PowerLoad(
                id="b",
                basis="Synthetic load",
                steady_a=0.20000000000000004,
                startup_a=0.20000000000000004,
                startup_s=0,
            ),
        ),
    )
    checks = {check.id.rsplit("/", 1)[-1]: check for check in power_budget_checks(_analysis(rail))}
    assert checks["steady-current"].status == "FAIL"
    assert checks["startup-current"].status == "FAIL"


def test_extreme_finite_loads_do_not_overflow_report():
    rail = PowerRail(
        id="rail",
        basis="Synthetic rail",
        voltage_v=1e300,
        continuous_limit_a=1e300,
        peak_limit_a=1e300,
        peak_duration_limit_s=1,
        loads=(
            PowerLoad(id="a", basis="Synthetic load", steady_a=1e308, startup_a=1e308, startup_s=0),
            PowerLoad(id="b", basis="Synthetic load", steady_a=1e308, startup_a=1e308, startup_s=0),
        ),
    )
    checks = {check.id.rsplit("/", 1)[-1]: check for check in power_budget_checks(_analysis(rail))}
    assert checks["steady-current"].status == "FAIL"
    assert checks["startup-current"].status == "FAIL"
    assert checks["steady-current"].observed is None
    assert checks["steady-power"].observed is None
