"""Project-authored capacitor stored-energy limits."""

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorStoredEnergyLimit(StrictModel):
    """Maximum stored energy at the reviewed maximum capacitor voltage."""

    maximum_effective_capacitance_f: ElectricalPositive
    maximum_internal_voltage_v: ElectricalPositive
    allowable_stored_energy_j: ElectricalPositive
    capacitance_basis: NonEmptyText
    voltage_basis: NonEmptyText
    energy_limit_basis: NonEmptyText
