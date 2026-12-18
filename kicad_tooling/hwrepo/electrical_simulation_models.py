"""Typed contracts for project-authored electrical budgets and simulator cases."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Literal, TypeAlias

from pydantic import Field, StringConstraints, model_validator

from .model_primitives import (
    Digest,
    ElectricalPositive,
    FiniteMeasure,
    Identifier,
    NonEmptyText,
    NonNegativeMeasure,
    RepositoryPath,
    StrictModel,
)

# Electrical analysis uses explicit engineering limits and model-review bindings.
SpiceExpression = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z0-9_().,+*/ ^-]+$", min_length=1),
]


class PowerLoad(StrictModel):
    id: Identifier
    basis: NonEmptyText
    steady_a: NonNegativeMeasure
    startup_a: NonNegativeMeasure
    startup_s: NonNegativeMeasure

    @model_validator(mode="after")
    def startup_excess_has_duration(self) -> PowerLoad:
        if self.startup_a > self.steady_a and self.startup_s == 0:
            raise ValueError("Startup current above steady current requires a positive duration")
        return self


class PowerRail(StrictModel):
    id: Identifier
    basis: NonEmptyText
    voltage_v: ElectricalPositive
    continuous_limit_a: ElectricalPositive
    peak_limit_a: ElectricalPositive
    peak_duration_limit_s: ElectricalPositive
    loads: Annotated[tuple[PowerLoad, ...], Field(min_length=1)]
    continuous_limit_w: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    peak_limit_w: ElectricalPositive | None = Field(default=None, exclude_if=lambda v: v is None)
    power_limit_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)
    maximum_power_voltage_v: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    startup_excess_energy_limit_j: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    startup_excess_energy_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    startup_excess_charge_limit_c: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    startup_excess_charge_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_period_s: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_average_limit_w: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)
    repeated_start_rms_limit_a: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_rms_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_overload_duty_limit: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_overload_duty_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_energy_window_s: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_energy_limit_j: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    repeated_start_energy_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    peak_power_duration_limit_s: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def unique_loads(self) -> PowerRail:
        duty = (self.repeated_start_overload_duty_limit, self.repeated_start_overload_duty_basis)
        if any(item is not None for item in duty) and (
            any(item is None for item in duty)
            or self.repeated_start_period_s is None
            or self.continuous_limit_w is None
            or (self.repeated_start_overload_duty_limit or 0) > 1
        ):
            raise ValueError("Overload duty requires a limit at most one, basis, period and power")
        if (self.startup_excess_charge_limit_c is None) != (
            self.startup_excess_charge_basis is None
        ):
            raise ValueError("Startup excess charge requires a limit and reviewed basis")
        if (self.repeated_start_rms_limit_a is None) != (self.repeated_start_rms_basis is None) or (
            self.repeated_start_rms_limit_a is not None and self.repeated_start_period_s is None
        ):
            raise ValueError("Repeated RMS current requires a limit, basis and period")
        window = (
            self.repeated_start_energy_window_s,
            self.repeated_start_energy_limit_j,
            self.repeated_start_energy_basis,
        )
        if any(item is not None for item in window) and (
            any(item is None for item in window)
            or self.repeated_start_period_s is None
            or self.continuous_limit_w is None
        ):
            raise ValueError(
                "Repeated energy requires a window, limit, basis, period and continuous power"
            )
        average = (self.repeated_start_average_limit_w, self.repeated_start_basis)
        if any(item is not None for item in average) and (
            any(item is None for item in average)
            or self.repeated_start_period_s is None
            or self.maximum_power_voltage_v is None
        ):
            raise ValueError("Repeated average power requires limit, basis, period and voltage")
        if self.repeated_start_period_s is not None and all(
            item is None
            for item in (
                self.repeated_start_average_limit_w,
                self.repeated_start_rms_limit_a,
                self.repeated_start_energy_limit_j,
                self.repeated_start_overload_duty_limit,
            )
        ):
            raise ValueError("Repeated startup period requires at least one reviewed limit")
        if self.repeated_start_period_s is not None and any(
            load.startup_a > load.steady_a and load.startup_s > self.repeated_start_period_s
            for load in self.loads
        ):
            raise ValueError("Startup excess duration cannot exceed the repeated start period")
        if (self.startup_excess_energy_limit_j is None) != (
            self.startup_excess_energy_basis is None
        ):
            raise ValueError("Startup excess energy requires a reviewed basis")
        if self.startup_excess_energy_limit_j is not None and self.continuous_limit_w is None:
            raise ValueError("Startup excess energy requires a continuous watt limit")
        if self.peak_power_duration_limit_s is not None and self.continuous_limit_w is None:
            raise ValueError("Peak power duration requires a continuous power limit")
        if (self.continuous_limit_w is not None or self.peak_limit_w is not None) != (
            self.power_limit_basis is not None
        ):
            raise ValueError("Rail power limits require a reviewed basis")
        if (self.power_limit_basis is None) != (self.maximum_power_voltage_v is None):
            raise ValueError("Rail power limits require a maximum operating voltage")
        if (
            self.maximum_power_voltage_v is not None
            and self.maximum_power_voltage_v < self.voltage_v
        ):
            raise ValueError("Maximum power voltage cannot be below nominal rail voltage")
        if (
            self.continuous_limit_w is not None
            and self.peak_limit_w is not None
            and self.peak_limit_w < self.continuous_limit_w
        ):
            raise ValueError("Peak power limit cannot be below continuous power limit")
        if len({load.id for load in self.loads}) != len(self.loads):
            raise ValueError("Load IDs must be unique within a rail")
        if self.peak_limit_a < self.continuous_limit_a:
            raise ValueError("Peak rating cannot be below continuous rating")
        return self


class SimulationMeasure(StrictModel):
    id: Identifier
    expression: SpiceExpression
    statistic: Literal["min", "max", "avg", "rms", "pp"]
    unit: Literal["V", "A", "W", "dB", "rad", "ratio"]
    start: NonNegativeMeasure
    stop: ElectricalPositive
    minimum: FiniteMeasure | None = None
    maximum: FiniteMeasure | None = None

    @model_validator(mode="after")
    def bounded_window(self) -> SimulationMeasure:
        if self.stop <= self.start:
            raise ValueError("Measurement stop must exceed start")
        if self.minimum is None and self.maximum is None:
            raise ValueError("A measurement needs at least one acceptance limit")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("Measurement minimum exceeds maximum")
        return self


class SimulationModel(StrictModel):
    id: Identifier
    basis: NonEmptyText
    deck: RepositoryPath
    # All paths are repository-relative. Includes must be explicitly inventoried.
    model_sha256: Mapping[RepositoryPath, Digest]
    source_sha256: Mapping[RepositoryPath, Digest]
    measures: Annotated[tuple[SimulationMeasure, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def complete_model_binding(self) -> SimulationModel:
        if self.deck not in self.model_sha256 or not self.source_sha256:
            raise ValueError("Bind the deck, all model dependencies, and reviewed design sources")
        if len({item.id for item in self.measures}) != len(self.measures):
            raise ValueError("Measurement IDs must be unique")
        return self


class TransientAnalysis(SimulationModel):
    analysis: Literal["tran"] = "tran"
    step_s: ElectricalPositive
    stop_s: ElectricalPositive

    @model_validator(mode="after")
    def transient_windows(self) -> TransientAnalysis:
        if self.step_s >= self.stop_s:
            raise ValueError("Transient step must be smaller than stop")
        for measure in self.measures:
            if measure.stop > self.stop_s or measure.stop - measure.start < self.step_s:
                raise ValueError(
                    "Transient measurement window is outside the run or below its step"
                )
        return self


class FrequencyAnalysis(SimulationModel):
    analysis: Literal["ac"] = "ac"
    start_hz: ElectricalPositive
    stop_hz: ElectricalPositive
    points_per_decade: Annotated[int, Field(ge=10, le=10000)] = 100

    @model_validator(mode="after")
    def frequency_windows(self) -> FrequencyAnalysis:
        if self.stop_hz <= self.start_hz:
            raise ValueError("Frequency stop must exceed start")
        for measure in self.measures:
            if measure.start < self.start_hz or measure.stop > self.stop_hz:
                raise ValueError("Frequency measurement window is outside the sweep")
        return self


class PowerAnalysis(StrictModel):
    mode: Literal["required"] = "required"
    rails: Annotated[tuple[PowerRail, ...], Field(min_length=1)]
    startup: Annotated[tuple[TransientAnalysis, ...], Field(min_length=1)]
    steady_state: Annotated[tuple[TransientAnalysis, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_rails(self) -> PowerAnalysis:
        if len({rail.id for rail in self.rails}) != len(self.rails):
            raise ValueError("Power rail IDs must be unique")
        for case in self.startup:
            if not any(m.unit == "A" and m.statistic == "max" for m in case.measures):
                raise ValueError("Every startup case needs a peak current limit")
        for case in self.steady_state:
            if not all(
                any(m.unit == unit and m.statistic == "avg" for m in case.measures)
                for unit in ("A", "W")
            ):
                raise ValueError("Every steady-state case needs average current and power limits")
        return self


class HighFrequencyAnalysis(StrictModel):
    mode: Literal["required"] = "required"
    basis: NonEmptyText
    frequency_hz: ElectricalPositive
    rise_time_s: ElectricalPositive
    sweeps: Annotated[tuple[FrequencyAnalysis, ...], Field(min_length=1)]
    waveforms: Annotated[tuple[TransientAnalysis, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def waveform_resolution(self) -> HighFrequencyAnalysis:
        for case in self.waveforms:
            if case.step_s > min(self.rise_time_s / 10, 1 / (20 * self.frequency_hz)):
                raise ValueError(
                    "Waveform step needs at least 10 samples per rise and 20 per cycle"
                )
            if case.stop_s < 2 / self.frequency_hz:
                raise ValueError("Waveform run must cover at least two nominal cycles")
        return self


SimulationCase: TypeAlias = Annotated[
    TransientAnalysis | FrequencyAnalysis,
    Field(discriminator="analysis"),
]
