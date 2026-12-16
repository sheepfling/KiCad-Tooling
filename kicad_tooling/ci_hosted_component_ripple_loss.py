"""Native synthetic ripple-loss controls for the component fixture lane."""

from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.netlist_contract_models import NetlistContract


def native_ripple_loss_status(observed: NetlistContract, allowance: float) -> str:
    requirement = ComponentVoltageRatingRequirement(
        id="loss-control",
        reference="C1",
        expected_symbol="Device:C",
        expected_footprint="Synthetic:0603",
        expected_part_id="CAP-0603-16V",
        pins=("C1.1", "C1.2"),
        nets=("VLOAD", "GND"),
        rated_working_voltage_v=24,
        maximum_expected_voltage_v=15,
        maximum_utilization_fraction=0.8,
        rating_source="Synthetic datasheet",
        rating_conditions="Synthetic conditions",
        stress_basis="Synthetic voltage envelope",
        ripple_allowable_current_a_rms=1.25,
        maximum_expected_ripple_current_a_rms=1,
        ripple_current_basis="Synthetic RMS envelope",
        ripple_rating_source="Synthetic ripple table",
        ripple_rating_conditions="Synthetic frequency",
        ripple_esr_max_ohm=0.1,
        ripple_loss_allowable_w=allowance,
        ripple_loss_basis="Synthetic thermal review",
    )
    checks = component_voltage_rating_checks(
        ComponentVoltageRatingAnalysis(basis="Synthetic loss review", requirements=(requirement,)),
        observed,
    )
    if any(c.status != "PASS" for c in checks if not c.id.endswith("/ripple-loss")):
        raise ValueError("Native ripple-loss identity or other checks failed")
    return next(c.status for c in checks if c.id.endswith("/ripple-loss"))
