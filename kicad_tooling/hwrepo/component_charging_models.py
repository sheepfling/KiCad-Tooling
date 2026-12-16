"""Reviewed linear-ramp capacitor charging envelope."""

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class CapacitorChargingEnvelope(StrictModel):
    """Source-current budget for a declared linear capacitor voltage ramp."""

    maximum_capacitance_f: ElectricalPositive
    voltage_change_v: ElectricalPositive
    minimum_ramp_s: ElectricalPositive
    concurrent_load_a: NonNegativeMeasure
    allowable_source_current_a: ElectricalPositive
    capacitance_basis: NonEmptyText
    ramp_basis: NonEmptyText
    source_current_basis: NonEmptyText
