"""Check reviewed resistive DC fault-current bounds."""

from .electrical_report_models import ElectricalCheck
from .fuse_interrupting_models import FuseInterruptingRating
from .rating_utilization import exact_measure, finite_fraction_display


def dc_fault_current_bound_matches(rating: FuseInterruptingRating) -> bool:
    """Return whether the declared voltage and fault-current bounds cover V/R."""
    basis = rating.dc_fault_current_basis
    if basis is None:
        return True
    return basis.maximum_source_voltage_v <= rating.maximum_circuit_voltage_v and exact_measure(
        basis.maximum_source_voltage_v
    ) <= exact_measure(rating.prospective_fault_current_a) * exact_measure(
        basis.minimum_fault_loop_resistance_ohm
    )


def dc_fault_range_covers_source(
    rating: FuseInterruptingRating, minimum: float, maximum: float
) -> bool:
    """Check a coordination range against optional reviewed DC source extrema."""
    basis = rating.dc_fault_current_basis
    if (
        basis is None
        or basis.minimum_source_voltage_v is None
        or basis.maximum_fault_loop_resistance_ohm is None
    ):
        return True
    return exact_measure(minimum) * exact_measure(
        basis.maximum_fault_loop_resistance_ohm
    ) <= exact_measure(basis.minimum_source_voltage_v) and exact_measure(
        basis.maximum_source_voltage_v
    ) <= exact_measure(maximum) * exact_measure(basis.minimum_fault_loop_resistance_ohm)


def dc_fault_current_check(
    rating: FuseInterruptingRating, *, check_id: str
) -> ElectricalCheck | None:
    """Report the conservative resistive fault-current calculation."""
    basis = rating.dc_fault_current_basis
    if basis is None:
        return None
    current = exact_measure(basis.maximum_source_voltage_v) / exact_measure(
        basis.minimum_fault_loop_resistance_ohm
    )
    display = finite_fraction_display(current)
    text = f"{display:g} A" if display is not None else "outside report range"
    return ElectricalCheck(
        id=check_id,
        status="PASS" if dc_fault_current_bound_matches(rating) else "FAIL",
        detail=(
            f"Resistive DC fault bound {text} must fit declared "
            f"{rating.prospective_fault_current_a:g} A and {rating.maximum_circuit_voltage_v:g} V. "
            f"Basis: {basis.basis}."
        ),
        observed=display,
        unit="A",
    )
