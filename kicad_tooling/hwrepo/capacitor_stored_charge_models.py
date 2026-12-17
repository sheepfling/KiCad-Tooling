"""Project-authored capacitor stored-charge limits."""

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorStoredChargeLimit(StrictModel):
    """Maximum charge at the reviewed effective capacitance and voltage."""

    maximum_effective_capacitance_f: ElectricalPositive
    maximum_internal_voltage_v: ElectricalPositive
    allowable_stored_charge_c: ElectricalPositive
    capacitance_basis: NonEmptyText
    voltage_basis: NonEmptyText
    charge_limit_basis: NonEmptyText
