"""Shared fuse interrupting scope for dependent coordination checks."""

from .fuse_dc_fault_current import dc_fault_current_bound_matches
from .fuse_interrupting_models import FuseInterruptingRating
from .rating_utilization import exact_measure


def fuse_interrupting_scope_matches(rating: FuseInterruptingRating) -> bool:
    """Require voltage, circuit kind and any authored DC time-constant scope."""
    if (
        rating.circuit_kind != rating.rated_circuit_kind
        or rating.maximum_circuit_voltage_v > rating.rated_interrupting_voltage_v
    ):
        return False
    if not dc_fault_current_bound_matches(rating):
        return False
    scope = rating.dc_time_constant
    if scope is None:
        return True
    if scope.maximum_circuit_time_constant_s > scope.rated_maximum_time_constant_s:
        return False
    parameters = scope.circuit_parameters
    return parameters is None or (
        exact_measure(parameters.maximum_inductance_h)
        <= exact_measure(scope.maximum_circuit_time_constant_s)
        * exact_measure(parameters.minimum_resistance_ohm)
    )
