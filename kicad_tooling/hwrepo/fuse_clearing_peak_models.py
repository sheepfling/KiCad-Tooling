"""Reviewed peak let-through current for a fuse clearing range."""

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class FuseClearingPeak(StrictModel):
    """A peak current upper bound over the parent clearing-bound range."""

    maximum_peak_current_a: ElectricalPositive
    basis: NonEmptyText
    conditions_basis: NonEmptyText
