"""Review aggregate current capacity of a mapped via bank."""

from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel
from .rating_utilization import exact_measure


class ViaBankCurrentScope(StrictModel):
    """Reviewed bank current and per-via allocation assumptions."""

    maximum_bank_current_a: ElectricalPositive
    allowable_current_per_via_a: ElectricalPositive
    current_basis: NonEmptyText
    allocation_basis: NonEmptyText


def via_bank_current_check(
    scope: ViaBankCurrentScope, prefix: str, centers: set[tuple[int, int]]
) -> ElectricalCheck:
    """Check aggregate capacity using distinct native via centers."""
    capacity = len(centers) * exact_measure(scope.allowable_current_per_via_a)
    return ElectricalCheck(
        id=f"{prefix}/bank-current",
        status="PASS" if exact_measure(scope.maximum_bank_current_a) <= capacity else "FAIL",
        detail=(
            f"{len(centers)} distinct vias at {scope.allowable_current_per_via_a:g} A each "
            f"must cover {scope.maximum_bank_current_a:g} A. Current basis: {scope.current_basis}. "
            f"Allocation basis: {scope.allocation_basis}."
        ),
    )
