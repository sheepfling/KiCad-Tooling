"""Review aggregate current capacity of a mapped via bank."""

from pydantic import Field

from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, PositiveCount, StrictModel
from .rating_utilization import exact_measure


class ViaBankCurrentScope(StrictModel):
    """Reviewed bank current and per-via allocation assumptions."""

    maximum_bank_current_a: ElectricalPositive
    allowable_current_per_via_a: ElectricalPositive
    current_basis: NonEmptyText
    allocation_basis: NonEmptyText
    unavailable_center_count: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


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


def via_bank_surviving_current_check(
    scope: ViaBankCurrentScope, prefix: str, centers: set[tuple[int, int]]
) -> ElectricalCheck | None:
    """Screen capacity after the reviewed number of distinct centers is unavailable."""
    unavailable = scope.unavailable_center_count
    if unavailable is None:
        return None
    remaining = max(0, len(centers) - unavailable)
    capacity = remaining * exact_measure(scope.allowable_current_per_via_a)
    return ElectricalCheck(
        id=f"{prefix}/surviving-bank-current",
        status="PASS" if exact_measure(scope.maximum_bank_current_a) <= capacity else "FAIL",
        detail=(
            f"{len(centers)} distinct vias minus {unavailable} unavailable centers leaves "
            f"{remaining} at {scope.allowable_current_per_via_a:g} A each for "
            f"{scope.maximum_bank_current_a:g} A. Allocation basis: {scope.allocation_basis}. "
            "Actual current sharing is not established."
        ),
    )
