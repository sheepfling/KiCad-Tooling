"""Compare upstream fuse rating scope with the reviewed circuit conditions."""

from .fuse_interrupting_models import FuseInterruptingRating
from .fuse_selectivity_models import FuseSelectivity


def upstream_time_constant_matches(rating: FuseInterruptingRating, spec: FuseSelectivity) -> bool:
    """Require an upstream DC rating to cover any reviewed circuit L/R bound."""
    circuit = rating.dc_time_constant
    upstream = spec.upstream_rated_maximum_time_constant_s
    if circuit is None:
        return upstream is None
    return upstream is not None and circuit.maximum_circuit_time_constant_s <= upstream
