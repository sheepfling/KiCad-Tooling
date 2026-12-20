"""Exercise exact terminal identity against the native balancing export."""

from .hwrepo.capacitor_series_models import (
    SeriesCapacitorBalanceResistor,
    SeriesCapacitorMember,
    SeriesCapacitorSharing,
)
from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.netlist_contract_models import NetlistContract


def capacitor_balance_exact_pins(
    observed: NetlistContract,
    requirements: tuple[ComponentVoltageRatingRequirement, ...],
    members: tuple[SeriesCapacitorMember, ...],
    resistors: tuple[SeriesCapacitorBalanceResistor, ...],
) -> tuple[str, str]:
    """Compare valid native evidence with a case-distinct authored terminal."""
    statuses: list[str] = []
    for wrong in (False, True):
        first = resistors[0]
        if wrong:
            first = first.model_copy(update={"pins": ("R1.1a", first.pins[1])})
        group = SeriesCapacitorSharing(
            id="stack",
            members=members,
            maximum_stack_voltage_v=19.2,
            basis="Synthetic ideal stack",
            dc_balancing=(first, *resistors[1:]),
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic exact terminal review",
                requirements=requirements,
                series_sharing=(group,),
            ),
            observed,
        )
        statuses.append(next(c.status for c in checks if c.id == "capacitor-series/stack/topology"))
    return statuses[0], statuses[1]
