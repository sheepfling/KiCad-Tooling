"""Reconcile reviewed capacitor ripple peaks with polarity stress bounds."""

from fractions import Fraction

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def ripple_voltage_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    spectrum = requirement.ripple_spectrum
    envelope = spectrum.voltage_envelope if spectrum is not None else None
    if envelope is None:
        return ()
    ids = (f"{base}/ripple-forward-envelope", f"{base}/ripple-reverse-envelope")
    if not applicable:
        return tuple(
            ElectricalCheck(id=id_, status="NOT_APPLICABLE", detail="Native evidence differs.")
            for id_ in ids
        )
    forward = max(
        Fraction(0),
        exact_measure(envelope.maximum_dc_voltage_v)
        + exact_measure(envelope.maximum_positive_excursion_v),
    )
    reverse = max(
        Fraction(0),
        -exact_measure(envelope.minimum_dc_voltage_v)
        + exact_measure(envelope.maximum_negative_excursion_v),
    )
    limits = (
        requirement.maximum_expected_voltage_v,
        requirement.maximum_expected_reverse_voltage_v or 0,
    )
    return tuple(
        ElectricalCheck(
            id=id_,
            status="PASS" if stress <= exact_measure(limit) else "FAIL",
            detail=(
                f"Bounded {polarity} ripple voltage must fit declared stress {limit:g} V. "
                f"Bias: {envelope.bias_basis}. Peaks: {envelope.excursion_basis}."
            ),
            observed=finite_fraction_display(stress),
            unit="V",
        )
        for id_, stress, limit, polarity in zip(
            ids, (forward, reverse), limits, ("forward", "reverse"), strict=True
        )
    )
