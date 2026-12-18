"""Check authored DC fault-loop L/R bounds against fuse rating scope."""

from .electrical_report_models import ElectricalCheck
from .fuse_interrupting_models import FuseDcTimeConstantScope
from .rating_utilization import exact_measure, finite_fraction_display


def dc_time_constant_calculation(
    scope: FuseDcTimeConstantScope, *, check_id: str
) -> ElectricalCheck | None:
    """Verify that the declared time constant bounds the reviewed L/R inputs."""
    parameters = scope.circuit_parameters
    if parameters is None:
        return None
    calculated = exact_measure(parameters.maximum_inductance_h) / exact_measure(
        parameters.minimum_resistance_ohm
    )
    display = finite_fraction_display(calculated)
    text = f"{display:g} s" if display is not None else "outside report range"
    return ElectricalCheck(
        id=check_id,
        status="PASS"
        if calculated <= exact_measure(scope.maximum_circuit_time_constant_s)
        else "FAIL",
        detail=(
            f"Conservative L/R bound {text} must fit declared "
            f"{scope.maximum_circuit_time_constant_s:g} s. Basis: {parameters.basis}."
        ),
        observed=display,
        unit="s",
    )
