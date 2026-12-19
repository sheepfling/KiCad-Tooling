"""Reviewed connector fault peak withstand bound."""

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class ConnectorFusePeakLimit(StrictModel):
    """Maximum permissible peak current through the mapped contact."""

    maximum_contact_peak_current_a: ElectricalPositive
    basis: NonEmptyText
