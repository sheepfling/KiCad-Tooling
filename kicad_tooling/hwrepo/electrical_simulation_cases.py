"""Project authored electrical requirements into ordered simulator cases."""

from __future__ import annotations

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_simulation_models import (
    HighFrequencyAnalysis,
    PowerAnalysis,
    SimulationCase,
)


def simulation_cases(contract: ElectricalAnalysisContract) -> tuple[SimulationCase, ...]:
    """Return cases in the same order used by fresh and retained reports."""
    cases: list[SimulationCase] = []
    power: PowerAnalysis | AnalysisNotApplicable | AnalysisPending = contract.power
    if isinstance(power, PowerAnalysis):
        cases.extend((*power.startup, *power.steady_state))
    high_frequency: HighFrequencyAnalysis | AnalysisNotApplicable | AnalysisPending = (
        contract.high_frequency
    )
    if isinstance(high_frequency, HighFrequencyAnalysis):
        cases.extend((*high_frequency.sweeps, *high_frequency.waveforms))
    return tuple(cases)
