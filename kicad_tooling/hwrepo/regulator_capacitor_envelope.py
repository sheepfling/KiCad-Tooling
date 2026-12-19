"""Reviewed effective capacitance and ESR windows for regulator passives."""

from decimal import Decimal
from fractions import Fraction
from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class CapacitorWorkingVoltage(StrictModel):
    """Reviewed maximum applied voltage and derated component rating."""

    maximum_applied_v: NonNegativeMeasure
    allowable_v: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


class RegulatorCapacitorEnvelope(StrictModel):
    """Independent reviewed bounds for one mapped capacitor under operating conditions."""

    minimum_retained_fraction: ElectricalPositive
    maximum_retained_fraction: ElectricalPositive
    minimum_effective_pf: ElectricalPositive
    maximum_effective_pf: ElectricalPositive
    minimum_esr_ohms: NonNegativeMeasure
    maximum_esr_ohms: NonNegativeMeasure
    allowed_minimum_esr_ohms: NonNegativeMeasure
    allowed_maximum_esr_ohms: NonNegativeMeasure
    working_voltage: CapacitorWorkingVoltage | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "RegulatorCapacitorEnvelope":
        if not 0 < self.minimum_retained_fraction <= self.maximum_retained_fraction:
            raise ValueError("Capacitance retention bounds are reversed")
        if self.minimum_effective_pf > self.maximum_effective_pf:
            raise ValueError("Effective capacitance limits are reversed")
        if self.minimum_esr_ohms > self.maximum_esr_ohms or (
            self.allowed_minimum_esr_ohms > self.allowed_maximum_esr_ohms
        ):
            raise ValueError("ESR bounds are reversed")
        return self


def regulator_capacitor_envelope_issues(
    envelope: RegulatorCapacitorEnvelope, nominal_pf: Decimal, reference: str
) -> tuple[str, ...]:
    """Compare reviewed retention and ESR bounds with the allowed operating window."""
    nominal = Fraction(nominal_pf)
    low = nominal * Fraction(str(envelope.minimum_retained_fraction))
    high = nominal * Fraction(str(envelope.maximum_retained_fraction))
    issues: list[str] = []
    if low < Fraction(str(envelope.minimum_effective_pf)) or high > Fraction(
        str(envelope.maximum_effective_pf)
    ):
        issues.append(
            f"{reference} effective capacitance exceeds reviewed limits ({envelope.basis})"
        )
    if Fraction(str(envelope.minimum_esr_ohms)) < Fraction(
        str(envelope.allowed_minimum_esr_ohms)
    ) or Fraction(str(envelope.maximum_esr_ohms)) > Fraction(
        str(envelope.allowed_maximum_esr_ohms)
    ):
        issues.append(f"{reference} ESR exceeds reviewed limits ({envelope.basis})")
    voltage = envelope.working_voltage
    if voltage is not None and Fraction(str(voltage.maximum_applied_v)) > (
        Fraction(str(voltage.allowable_v)) * Fraction(str(voltage.maximum_utilization_fraction))
    ):
        issues.append(f"{reference} working voltage exceeds reviewed limit ({voltage.basis})")
    return tuple(issues)
