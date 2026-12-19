"""Reviewed passive capacitor discharge requirements."""

from pydantic import Field, model_validator

from .capacitor_discharge_injected_stress_models import CapacitorInjectedDischargeStress
from .capacitor_discharge_injection import CapacitorDischargeInjection
from .capacitor_discharge_path_models import CapacitorDischargeResistor
from .capacitor_discharge_resistance_scope import validate_discharge_resistance_scope
from .capacitor_discharge_stress_models import CapacitorDischargeStress
from .capacitor_resistive_bypass_models import CapacitorResistiveBypass
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorDischargeTime(StrictModel):
    """Worst-case ideal RC discharge between positive voltage thresholds."""

    maximum_effective_capacitance_f: ElectricalPositive
    maximum_discharge_resistance_ohm: ElectricalPositive
    maximum_initial_voltage_v: ElectricalPositive
    target_voltage_v: ElectricalPositive
    allowable_duration_s: ElectricalPositive
    capacitance_basis: NonEmptyText
    resistance_basis: NonEmptyText
    voltage_basis: NonEmptyText
    duration_basis: NonEmptyText
    resistor: CapacitorDischargeResistor | None = None
    stress: CapacitorDischargeStress | None = None
    bypass: CapacitorResistiveBypass | None = None
    injection: CapacitorDischargeInjection | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    injected_stress: CapacitorInjectedDischargeStress | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def descending_voltage(self) -> "CapacitorDischargeTime":
        if (
            self.injection is not None
            and self.injection.source_endpoint is not None
            and self.resistor is None
        ):
            raise ValueError("Mapped injection source requires a mapped discharge resistor")
        if self.injected_stress is not None:
            if self.injection is None or self.resistor is None or self.stress is not None:
                raise ValueError(
                    "Injected stress requires injection, mapped resistor and no unloaded stress"
                )
            if self.injected_stress.minimum_resistance_ohm > self.maximum_discharge_resistance_ohm:
                raise ValueError("Minimum discharge resistance cannot exceed maximum")
            if (
                self.resistor.minimum_nominal_ohm is not None
                and self.resistor.minimum_nominal_ohm < self.injected_stress.minimum_resistance_ohm
            ):
                raise ValueError("Nominal discharge resistance falls below the stress bound")
        if (
            self.injection is not None
            and self.injection.maximum_current_a > 0
            and self.stress is not None
        ):
            raise ValueError(
                "Discharge stress with persistent injection requires a separate stress model"
            )
        if self.bypass is not None and self.resistor is None:
            raise ValueError("Discharge bypass screening requires a mapped resistor")
        if (
            self.resistor is not None
            and self.resistor.maximum_nominal_ohm is not None
            and self.resistor.maximum_nominal_ohm > self.maximum_discharge_resistance_ohm
        ):
            raise ValueError("Nominal discharge resistance exceeds the time bound")
        if self.stress is not None:
            if self.resistor is None:
                raise ValueError("Discharge stress requires a mapped resistor")
            if self.stress.minimum_resistance_ohm > self.maximum_discharge_resistance_ohm:
                raise ValueError("Minimum discharge resistance cannot exceed maximum")
            if (
                self.resistor.minimum_nominal_ohm is not None
                and self.resistor.minimum_nominal_ohm < self.stress.minimum_resistance_ohm
            ):
                raise ValueError("Nominal discharge resistance falls below the stress bound")
        if self.maximum_initial_voltage_v <= self.target_voltage_v:
            raise ValueError("Discharge initial voltage must exceed target voltage")
        validate_discharge_resistance_scope(self)
        return self
