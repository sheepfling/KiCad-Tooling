"""Compare reviewed voltage envelopes for mapped decoupling capacitors."""

from .ic_decoupling_models import IcDecouplingCapacitorRequirement
from .rating_utilization import rating_utilization, utilization_text


def capacitor_voltage_issue(capacitor: IcDecouplingCapacitorRequirement) -> str | None:
    """Return an exceeded authored voltage limit, if applicable."""
    envelope = capacitor.voltage_envelope
    if envelope is None:
        return None
    utilization, passed = rating_utilization(
        envelope.maximum_expected_voltage_v,
        envelope.rated_working_voltage_v,
        envelope.maximum_utilization_fraction,
    )
    if passed:
        return None
    return (
        f"{capacitor.reference} voltage utilization {utilization_text(utilization)} exceeds "
        f"the reviewed limit {envelope.maximum_utilization_fraction:g}; "
        f"rating basis: {envelope.rating_basis}; stress basis: {envelope.stress_basis}"
    )
