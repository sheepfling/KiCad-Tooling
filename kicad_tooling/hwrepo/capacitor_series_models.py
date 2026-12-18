"""Reviewed capacitance bounds for ideal series voltage sharing."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import (
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeMeasure,
    Reference,
    StrictModel,
)


class SeriesCapacitorLeakageScreen(StrictModel):
    """Authored bound for screening the negligible-leakage assumption."""

    minimum_stack_voltage_v: ElectricalPositive
    maximum_total_leakage_a: NonNegativeMeasure
    maximum_leakage_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


class SeriesCapacitorMember(StrictModel):
    """Effective capacitance bounds for one voltage-rating requirement."""

    requirement_id: Identifier
    minimum_capacitance_f: ElectricalPositive
    maximum_capacitance_f: ElectricalPositive
    basis: NonEmptyText
    initial_voltage_min_v: NonNegativeMeasure | None = None
    initial_voltage_max_v: NonNegativeMeasure | None = None
    initial_voltage_basis: NonEmptyText | None = None
    minimum_nominal_capacitance_f: ElectricalPositive | None = None
    maximum_nominal_capacitance_f: ElectricalPositive | None = None
    nominal_capacitance_basis: NonEmptyText | None = None
    capacitance_tolerance_fraction: (
        Annotated[float, Field(ge=0, lt=1, allow_inf_nan=False)] | None
    ) = Field(default=None, exclude_if=lambda value: value is None)
    capacitance_tolerance_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def ordered_bounds(self) -> "SeriesCapacitorMember":
        if (self.capacitance_tolerance_fraction is None) != (
            self.capacitance_tolerance_basis is None
        ):
            raise ValueError("Capacitance tolerance requires its basis")
        if self.capacitance_tolerance_fraction is not None:
            if (
                self.minimum_nominal_capacitance_f is None
                or self.maximum_nominal_capacitance_f is None
            ):
                raise ValueError("Capacitance tolerance requires nominal bounds")
            from .rating_utilization import exact_measure

            tolerance = exact_measure(self.capacitance_tolerance_fraction)
            if max(
                exact_measure(self.minimum_nominal_capacitance_f),
                exact_measure(self.minimum_capacitance_f) / (1 - tolerance),
            ) > min(
                exact_measure(self.maximum_nominal_capacitance_f),
                exact_measure(self.maximum_capacitance_f) / (1 + tolerance),
            ):
                raise ValueError("Capacitance tolerance cannot fit the effective bounds")
        nominal = (
            self.minimum_nominal_capacitance_f,
            self.maximum_nominal_capacitance_f,
            self.nominal_capacitance_basis,
        )
        if any(value is not None for value in nominal) and any(value is None for value in nominal):
            raise ValueError("Nominal capacitance requires both bounds and a basis")
        if (
            self.minimum_nominal_capacitance_f is not None
            and self.maximum_nominal_capacitance_f is not None
            and self.minimum_nominal_capacitance_f > self.maximum_nominal_capacitance_f
        ):
            raise ValueError("Nominal capacitance bounds must be ordered")
        if self.minimum_capacitance_f > self.maximum_capacitance_f:
            raise ValueError("Minimum capacitance cannot exceed maximum capacitance")
        initial = (
            self.initial_voltage_min_v,
            self.initial_voltage_max_v,
            self.initial_voltage_basis,
        )
        if any(value is not None for value in initial) and any(value is None for value in initial):
            raise ValueError("Initial voltage requires minimum, maximum and basis")
        if (
            self.initial_voltage_min_v is not None
            and self.initial_voltage_max_v is not None
            and self.initial_voltage_min_v > self.initial_voltage_max_v
        ):
            raise ValueError("Initial voltage minimum cannot exceed maximum")
        return self


class SeriesCapacitorSharing(StrictModel):
    """Ordered ideal series stack with a reviewed maximum applied voltage."""

    id: Identifier
    members: Annotated[tuple[SeriesCapacitorMember, ...], Field(min_length=2)]
    maximum_stack_voltage_v: ElectricalPositive
    basis: NonEmptyText
    dc_balancing: tuple["SeriesCapacitorBalanceResistor", ...] = ()
    leakage_screen: SeriesCapacitorLeakageScreen | None = None
    single_short_fault_basis: NonEmptyText | None = None
    minimum_discharge_stack_voltage_v: NonNegativeMeasure | None = None
    discharge_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def unique_members(self) -> "SeriesCapacitorSharing":
        ids = [member.requirement_id.casefold() for member in self.members]
        initial = [member.initial_voltage_max_v for member in self.members]
        if (self.minimum_discharge_stack_voltage_v is None) != (self.discharge_basis is None):
            raise ValueError("Discharge review requires minimum stack voltage and basis")
        if self.minimum_discharge_stack_voltage_v is not None:
            if any(value is None for value in initial):
                raise ValueError(
                    "Discharge review requires initial voltage bounds for every member"
                )
            if self.minimum_discharge_stack_voltage_v > self.maximum_stack_voltage_v:
                raise ValueError("Discharge voltage exceeds maximum stack voltage")
        if any(value is not None for value in initial):
            if any(value is None for value in initial):
                raise ValueError("Initial voltage review requires every stack member")
            from .rating_utilization import exact_measure

            if sum(exact_measure(value) for value in initial if value is not None) > exact_measure(
                self.maximum_stack_voltage_v
            ):
                raise ValueError("Initial voltage bounds exceed maximum stack voltage")
            if self.minimum_discharge_stack_voltage_v is not None and exact_measure(
                self.minimum_discharge_stack_voltage_v
            ) > sum(exact_measure(value) for value in initial if value is not None):
                raise ValueError("Discharge minimum exceeds the initial stack voltage bounds")
        if self.single_short_fault_basis is not None and len(self.members) != 2:
            raise ValueError("Single-short voltage review requires exactly two capacitors")
        if self.leakage_screen is not None:
            if not self.dc_balancing:
                raise ValueError("Leakage screening requires DC balancing resistors")
            if self.leakage_screen.minimum_stack_voltage_v > self.maximum_stack_voltage_v:
                raise ValueError("Minimum stack voltage exceeds maximum stack voltage")
        if len(set(ids)) != len(ids):
            raise ValueError("Series capacitor members must be unique")
        if self.dc_balancing:
            if {item.requirement_id.casefold() for item in self.dc_balancing} != set(ids) or len(
                self.dc_balancing
            ) != len(ids):
                raise ValueError("DC balancing requires one resistor per capacitor member")
            if len({item.reference.casefold() for item in self.dc_balancing}) != len(ids):
                raise ValueError("DC balancing resistor references must be unique")
        return self


class SeriesCapacitorBalanceResistor(StrictModel):
    """Exact resistor identity and effective bounds across one capacitor."""

    requirement_id: Identifier
    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    pins: Annotated[tuple[Reference, Reference], Field(min_length=2, max_length=2)]
    nets: Annotated[tuple[NetName, NetName], Field(min_length=2, max_length=2)]
    minimum_ohms: ElectricalPositive
    maximum_ohms: ElectricalPositive
    basis: NonEmptyText
    negligible_leakage_basis: NonEmptyText
    minimum_nominal_ohm: ElectricalPositive | None = None
    maximum_nominal_ohm: ElectricalPositive | None = None
    nominal_basis: NonEmptyText | None = None
    tolerance_fraction: Annotated[float, Field(ge=0, lt=1, allow_inf_nan=False)] | None = None
    tolerance_basis: NonEmptyText | None = None
    allowable_power_w: ElectricalPositive | None = None
    power_rating_basis: NonEmptyText | None = None
    maximum_power_utilization: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)] | None = (
        None
    )
    allowable_voltage_v: ElectricalPositive | None = None
    voltage_rating_basis: NonEmptyText | None = None
    maximum_voltage_utilization: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)] | None = (
        None
    )

    @model_validator(mode="after")
    def valid_resistor(self) -> "SeriesCapacitorBalanceResistor":
        nominal = (self.minimum_nominal_ohm, self.maximum_nominal_ohm, self.nominal_basis)
        if any(value is not None for value in nominal) and any(value is None for value in nominal):
            raise ValueError("Balancing nominal resistance requires both bounds and a basis")
        if (self.tolerance_fraction is None) != (self.tolerance_basis is None):
            raise ValueError("Balancing tolerance requires its basis")
        if self.tolerance_fraction is not None and self.minimum_nominal_ohm is None:
            raise ValueError("Balancing tolerance requires nominal resistance bounds")
        if (
            self.minimum_nominal_ohm is not None
            and self.maximum_nominal_ohm is not None
            and self.minimum_nominal_ohm > self.maximum_nominal_ohm
        ):
            raise ValueError("Balancing nominal resistance bounds must be ordered")
        power = (self.allowable_power_w, self.power_rating_basis, self.maximum_power_utilization)
        if any(value is not None for value in power) and any(value is None for value in power):
            raise ValueError("Balancing power requires allowance, utilization and rating basis")
        voltage = (
            self.allowable_voltage_v,
            self.voltage_rating_basis,
            self.maximum_voltage_utilization,
        )
        if any(value is not None for value in voltage) and any(value is None for value in voltage):
            raise ValueError("Balancing voltage requires allowance, utilization and rating basis")
        if self.expected_symbol.casefold() != "device:r":
            raise ValueError("DC balancing requires the exact Device:R symbol")
        if self.nets[0] == self.nets[1]:
            raise ValueError("Balancing resistor must span distinct nets")
        if self.minimum_ohms > self.maximum_ohms:
            raise ValueError("Minimum resistance cannot exceed maximum resistance")
        from .capacitor_balance_resistance import balance_resistance_scope_feasible

        if not balance_resistance_scope_feasible(self):
            raise ValueError("Balancing tolerance cannot fit the reviewed resistance bounds")
        if len({pin.casefold() for pin in self.pins}) != 2 or any(
            "." not in pin or pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
            for pin in self.pins
        ):
            raise ValueError("Balancing pins must be distinct and belong to the resistor")
        return self


SeriesCapacitorSharing.model_rebuild()
