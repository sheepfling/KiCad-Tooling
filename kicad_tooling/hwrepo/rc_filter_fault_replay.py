"""Validate retained RC fault bounds against their source evidence."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .rc_filter_faults import rc_fault_dc_bounds

if TYPE_CHECKING:
    from .rc_filter_models import RcFilterCoverageEntry


def retained_rc_faults_match(entry: "RcFilterCoverageEntry") -> bool:
    limits, term, tolerance, resistance = (
        entry.fault_limits,
        entry.terminations,
        entry.resistor_tolerance_percent,
        entry.resistance_ohms,
    )
    if limits is None or term is None or tolerance is None or resistance is None:
        return False
    try:
        if entry.fault_resistance_decimal_ohms is None:
            return False
        exact = Fraction(entry.fault_resistance_decimal_ohms)
        if float(exact) != resistance:
            return False
        bounds = rc_fault_dc_bounds(exact, tolerance, term, limits)
        if tuple(result.fault for result in entry.fault_results) != tuple(bounds):
            return False
        for result in entry.fault_results:
            low, high = bounds[result.fault]
            if (result.minimum_output_v, result.maximum_output_v) != (float(low), float(high)):
                return False
            if entry.status == "COMPLETE" and (
                low < Fraction(str(limits.minimum_output_v))
                or high > Fraction(str(limits.maximum_output_v))
            ):
                return False
        return True
    except (ValueError, OverflowError, KeyError, ZeroDivisionError):
        return False
