"""Reviewed forward charge source delivery limits for an ideal RC path."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorChargeSourceLimits(StrictModel):
    """Optional sourced limits on a full ideal forward charge."""

    maximum_delivered_charge_c: ElectricalPositive | None = None
    charge_basis: NonEmptyText | None = None
    maximum_delivered_energy_j: ElectricalPositive | None = None
    energy_basis: NonEmptyText | None = None
    maximum_peak_power_w: ElectricalPositive | None = None
    power_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def require_limits_and_bases(self) -> "CapacitorChargeSourceLimits":
        pairs = (
            (self.maximum_delivered_charge_c, self.charge_basis),
            (self.maximum_delivered_energy_j, self.energy_basis),
            (self.maximum_peak_power_w, self.power_basis),
        )
        if not any(limit is not None for limit, _ in pairs) or any(
            (limit is None) != (basis is None) for limit, basis in pairs
        ):
            raise ValueError("Source delivery limits require matching reviewed bases")
        return self
