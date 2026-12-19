"""Project-authored requirements and coverage for signal-input dividers."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    ElectricalPositive,
    FiniteMeasure,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeMeasure,
    Reference,
    ResistorReference,
    StrictModel,
)
from .signal_divider_acquisition_replay import retained_acquisition_matches
from .signal_divider_clamp import SignalDividerUpperClamp
from .signal_divider_clamp_replay import retained_clamp_matches
from .signal_divider_dc_replay import retained_dc_matches
from .signal_divider_fault_replay import retained_faults_match
from .signal_divider_faults import SignalDividerFaultLimits, SignalDividerFaultResult
from .signal_divider_lower_clamp import SignalDividerLowerClamp
from .signal_divider_lower_clamp_replay import retained_lower_clamp_matches
from .signal_divider_power import SignalDividerPowerLimits
from .signal_divider_receiver_models import (
    SignalDividerAcquisitionBudget,
    SignalDividerDrivingResistance,
    SignalDividerInputCurrent,
    SignalDividerSourceResistance,
)
from .signal_divider_source_load import SignalDividerSourceLoadLimits
from .signal_divider_source_load_replay import retained_source_load_matches
from .signal_divider_stress_replay import retained_stress_matches
from .signal_divider_voltage import SignalDividerVoltageLimits

SignalDividerTolerancePercent = Annotated[float, Field(gt=0, lt=100, allow_inf_nan=False)]


class SignalDividerCoverageEntry(StrictModel):
    """One mapped divider compared with the exact exported native netlist."""

    id: Identifier
    receiver_reference: Identifier
    status: Literal["COMPLETE", "INCOMPLETE", "OUT_OF_RANGE"]
    source_net: NetName
    input_net: NetName
    reference_net: NetName
    formula: Literal["Vsource*Rbottom/(Rtop+Rbottom)"] = "Vsource*Rbottom/(Rtop+Rbottom)"
    input_current: SignalDividerInputCurrent | None = None
    source_resistance: SignalDividerSourceResistance | None = None
    driving_resistance: SignalDividerDrivingResistance | None = None
    acquisition_budget: SignalDividerAcquisitionBudget | None = None
    power_limits: SignalDividerPowerLimits | None = None
    voltage_limits: SignalDividerVoltageLimits | None = None
    source_load_limits: SignalDividerSourceLoadLimits | None = None
    calculated_source_current_minimum_a: FiniteMeasure | None = None
    calculated_source_current_maximum_a: FiniteMeasure | None = None
    fault_limits: SignalDividerFaultLimits | None = None
    fault_results: tuple[SignalDividerFaultResult, ...] = ()
    upper_clamp: SignalDividerUpperClamp | None = None
    lower_clamp: SignalDividerLowerClamp | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    calculated_lower_clamp_current_a: NonNegativeMeasure | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    lower_clamp_resistor_order: tuple[Identifier, Identifier] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    calculated_upper_clamp_current_a: NonNegativeMeasure | None = None
    calculated_driving_resistance_maximum_ohms: ElectricalPositive | None = None
    calculated_acquisition_required_ns: ElectricalPositive | None = None
    acquisition_resistor_order: tuple[Identifier, Identifier] | None = None
    clamp_resistor_order: tuple[Identifier, Identifier] | None = None
    stress_resistor_order: tuple[Identifier, Identifier] | None = None
    dc_resistor_order: tuple[Identifier, Identifier] | None = None
    calculated_upper_power_maximum_w: NonNegativeMeasure | None = None
    calculated_lower_power_maximum_w: NonNegativeMeasure | None = None
    calculated_upper_voltage_maximum_v: NonNegativeMeasure | None = None
    calculated_lower_voltage_maximum_v: NonNegativeMeasure | None = None
    unmodeled_capacitors: tuple[Identifier, ...] = ()
    unmodeled_tap_peers: tuple[Reference, ...] = ()
    calculated_loaded_input_minimum_v: FiniteMeasure | None = None
    calculated_loaded_input_maximum_v: FiniteMeasure | None = None
    nominal_resistance_ohms: Mapping[Identifier, ElectricalPositive] = Field(default_factory=dict)
    nominal_resistance_decimal_ohms: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    maximum_tolerance_percent: Mapping[Identifier, SignalDividerTolerancePercent] = Field(
        default_factory=dict
    )
    tolerance_basis: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    calculated_input_minimum_v: NonNegativeMeasure | None = None
    calculated_input_maximum_v: NonNegativeMeasure | None = None
    calculated_tolerance_input_minimum_v: NonNegativeMeasure | None = None
    calculated_tolerance_input_maximum_v: NonNegativeMeasure | None = None
    source_minimum_v: NonNegativeMeasure
    source_maximum_v: NonNegativeMeasure
    target_input_minimum_v: NonNegativeMeasure
    target_input_maximum_v: NonNegativeMeasure
    pin_nets: Mapping[Reference, tuple[NetName, ...]] = Field(default_factory=dict)
    basis: NonEmptyText
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def tolerance_evidence_is_paired(self) -> SignalDividerCoverageEntry:
        if (self.calculated_source_current_minimum_a is None) != (
            self.calculated_source_current_maximum_a is None
        ):
            raise ValueError("Divider source current bounds must be supplied together")
        if (
            self.calculated_source_current_minimum_a is not None
            and not retained_source_load_matches(self)
        ):
            raise ValueError(
                "Divider source current must match retained resistance and source evidence"
            )
        if (
            self.status == "COMPLETE"
            and self.source_load_limits is not None
            and self.calculated_source_current_minimum_a is None
        ):
            raise ValueError("Complete divider source load coverage requires calculated bounds")
        if self.fault_results and not retained_faults_match(self):
            raise ValueError(
                "Divider fault results must match retained resistance and source evidence"
            )
        if self.status == "COMPLETE" and self.fault_limits is not None and not self.fault_results:
            raise ValueError("Complete divider fault coverage requires calculated bounds")
        if self.upper_clamp is None and self.calculated_upper_clamp_current_a is not None:
            raise ValueError("Divider clamp current requires an authored clamp")
        if self.lower_clamp is None and self.calculated_lower_clamp_current_a is not None:
            raise ValueError("Divider lower clamp current requires an authored clamp")
        if self.calculated_lower_clamp_current_a is not None and not retained_lower_clamp_matches(
            self
        ):
            raise ValueError(
                "Divider lower clamp result must match retained resistance and source evidence"
            )
        if (
            self.status == "COMPLETE"
            and self.lower_clamp is not None
            and self.calculated_lower_clamp_current_a is None
        ):
            raise ValueError("Complete divider lower clamp coverage requires calculated current")
        if self.calculated_upper_clamp_current_a is not None and not retained_clamp_matches(self):
            raise ValueError(
                "Divider clamp result must match retained resistance and source evidence"
            )
        if (
            self.status == "COMPLETE"
            and self.upper_clamp is not None
            and (
                self.calculated_upper_clamp_current_a is None
                or self.calculated_upper_clamp_current_a > self.upper_clamp.maximum_injection_a
            )
        ):
            raise ValueError("Complete divider clamp coverage must meet the injection limit")
        if (self.calculated_upper_power_maximum_w is None) != (
            self.calculated_lower_power_maximum_w is None
        ):
            raise ValueError("Divider power results must be supplied together")
        if self.power_limits is None and self.calculated_upper_power_maximum_w is not None:
            raise ValueError("Divider power results require authored limits")
        if self.status == "COMPLETE" and (
            (self.power_limits is not None and self.calculated_upper_power_maximum_w is None)
            or (self.voltage_limits is not None and self.calculated_upper_voltage_maximum_v is None)
        ):
            raise ValueError("Complete divider stress coverage requires calculated bounds")
        if (self.power_limits is not None or self.voltage_limits is not None) and (
            self.source_resistance is None or len(self.maximum_tolerance_percent) != 2
        ):
            raise ValueError("Divider stress evidence requires source and both tolerances")
        if (self.calculated_upper_voltage_maximum_v is None) != (
            self.calculated_lower_voltage_maximum_v is None
        ):
            raise ValueError("Divider voltage results must be supplied together")
        if (
            self.calculated_upper_power_maximum_w is not None
            or self.calculated_upper_voltage_maximum_v is not None
        ) and not retained_stress_matches(self):
            raise ValueError(
                "Divider stress results must match retained resistance and source evidence"
            )
        if self.voltage_limits is None and self.calculated_upper_voltage_maximum_v is not None:
            raise ValueError("Divider voltage results require authored limits")
        if self.unmodeled_tap_peers and (
            self.status != "INCOMPLETE"
            or self.calculated_input_minimum_v is not None
            or self.calculated_loaded_input_minimum_v is not None
            or self.calculated_acquisition_required_ns is not None
        ):
            raise ValueError("Unmodeled tap peers require incomplete divider calculations")
        if len({pin.casefold() for pin in self.unmodeled_tap_peers}) != len(
            self.unmodeled_tap_peers
        ):
            raise ValueError("Unmodeled tap peer references must be unique")
        if (self.calculated_loaded_input_minimum_v is None) != (
            self.calculated_loaded_input_maximum_v is None
        ):
            raise ValueError("Loaded signal-divider bounds must be supplied together")
        if (
            self.input_current is None
            and self.source_resistance is None
            and self.calculated_loaded_input_minimum_v is not None
        ):
            raise ValueError(
                "Loaded signal-divider results require authored current or source resistance"
            )
        if (self.calculated_input_minimum_v is None) != (self.calculated_input_maximum_v is None):
            raise ValueError("Divider nominal voltage bounds must be supplied together")
        if (
            self.status == "COMPLETE"
            and self.maximum_tolerance_percent
            and (
                self.calculated_tolerance_input_minimum_v is None
                or self.calculated_tolerance_input_maximum_v is None
            )
        ):
            raise ValueError("Complete divider tolerance coverage requires calculated bounds")
        if self.calculated_input_minimum_v is not None and not retained_dc_matches(self):
            raise ValueError(
                "Divider DC results must match retained resistance and source evidence"
            )
        if self.status == "COMPLETE" and self.calculated_input_minimum_v is None:
            raise ValueError("Complete divider DC coverage requires calculated bounds")
        if self.status == "COMPLETE" and (
            (self.source_resistance is not None or self.input_current is not None)
            and self.calculated_loaded_input_minimum_v is None
            or self.driving_resistance is not None
            and self.calculated_driving_resistance_maximum_ohms is None
        ):
            raise ValueError("Complete divider DC coverage requires calculated bounds")
        if set(self.maximum_tolerance_percent) != set(self.tolerance_basis):
            raise ValueError("Signal-divider tolerance bounds must have matching source bases")
        if (self.driving_resistance is not None or self.acquisition_budget is not None) and (
            len(self.maximum_tolerance_percent) != 2
        ):
            raise ValueError(
                "Driving resistance and acquisition evidence require both resistor tolerances"
            )
        if (
            self.driving_resistance is None
            and self.calculated_driving_resistance_maximum_ohms is not None
        ):
            raise ValueError("Driving resistance results require an authored limit")
        if self.acquisition_budget is None and self.calculated_acquisition_required_ns is not None:
            raise ValueError("Acquisition results require an authored budget")
        if (
            self.status == "COMPLETE"
            and self.acquisition_budget is not None
            and (
                self.calculated_acquisition_required_ns is None
                or self.calculated_acquisition_required_ns
                > self.acquisition_budget.available_acquisition_ns
            )
        ):
            raise ValueError("Complete divider acquisition must meet the authored time budget")
        if self.calculated_acquisition_required_ns is not None and not retained_acquisition_matches(
            self
        ):
            raise ValueError(
                "Divider acquisition result must match retained resistance and budget evidence"
            )
        if not self.maximum_tolerance_percent and (
            self.calculated_tolerance_input_minimum_v is not None
            or self.calculated_tolerance_input_maximum_v is not None
        ):
            raise ValueError("Signal-divider tolerance results require authored tolerance bounds")
        if (self.calculated_tolerance_input_minimum_v is None) != (
            self.calculated_tolerance_input_maximum_v is None
        ):
            raise ValueError("Signal-divider tolerance voltage bounds must be supplied together")
        return self


class SignalDividerCoverageReport(StrictModel):
    """Coverage of explicitly mapped ADC/sensor divider requirements."""

    status: Literal["NOT_REQUESTED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = "NOT_REQUESTED"
    scope: NonEmptyText = (
        "Only explicitly mapped, positive-source, two-resistor divider networks are checked. "
        "The nominal calculation assumes an unloaded input and ideal source. Optional authored source resistance, current and "
        "tolerance bounds support a loaded DC interval; the check does not establish transient response, "
        "protection, or PCB behavior."
    )
    netlist_sha256: Digest | None = None
    entries: tuple[SignalDividerCoverageEntry, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def source_bound_when_configured(self) -> SignalDividerCoverageReport:
        if self.status == "NOT_REQUESTED" and self.entries:
            raise ValueError("Not-requested signal-divider coverage cannot contain entries")
        if self.status in {"COMPLETE", "INCOMPLETE"} and self.netlist_sha256 is None:
            raise ValueError("Configured signal-divider coverage must bind a native netlist hash")
        if self.status in {"COMPLETE", "INCOMPLETE"}:
            has_incomplete_entry = any(entry.status == "INCOMPLETE" for entry in self.entries)
            status_matches_entries = (
                bool(self.entries) and not has_incomplete_entry
                if self.status == "COMPLETE"
                else has_incomplete_entry
            )
            if not status_matches_entries:
                raise ValueError("Signal-divider coverage status must match its entries")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked signal-divider coverage must explain the evidence gap")
        return self


class SignalDividerResistorRequirement(StrictModel):
    """Exact resistor identity, terminal roles, and accepted nominal value range."""

    reference: ResistorReference
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    divider_pin: Reference
    outer_pin: Reference
    minimum_nominal_resistance_ohms: ElectricalPositive
    maximum_nominal_resistance_ohms: ElectricalPositive
    maximum_tolerance_percent: SignalDividerTolerancePercent | None = None
    tolerance_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def pins_and_range_are_valid(self) -> SignalDividerResistorRequirement:
        if any(
            pin.count(".") != 1 or pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
            for pin in (self.divider_pin, self.outer_pin)
        ):
            raise ValueError("Divider resistor pins must belong to their declared component")
        if self.divider_pin.casefold() == self.outer_pin.casefold():
            raise ValueError("Divider resistor terminal pins must differ")
        if self.minimum_nominal_resistance_ohms > self.maximum_nominal_resistance_ohms:
            raise ValueError("Divider resistor nominal range is reversed")
        if (self.maximum_tolerance_percent is None) != (self.tolerance_basis is None):
            raise ValueError("Divider resistor tolerance and its basis must be supplied together")
        return self


class SignalDividerRequirement(StrictModel):
    """One exact single-ended divider and its independently reviewed voltage window."""

    id: Identifier
    receiver_reference: Identifier
    expected_receiver_value: NonEmptyText
    expected_receiver_symbol: NonEmptyText
    expected_receiver_footprint: NonEmptyText
    receiver_pin: Reference
    expected_receiver_pin_function: NonEmptyText
    expected_receiver_electrical_type: Literal["input"] = "input"
    source_net: NetName
    input_net: NetName
    reference_net: NetName
    upper_resistor: SignalDividerResistorRequirement
    lower_resistor: SignalDividerResistorRequirement
    minimum_source_voltage_v: NonNegativeMeasure
    maximum_source_voltage_v: NonNegativeMeasure
    minimum_input_voltage_v: NonNegativeMeasure
    maximum_input_voltage_v: NonNegativeMeasure
    input_current: SignalDividerInputCurrent | None = None
    source_resistance: SignalDividerSourceResistance | None = None
    driving_resistance: SignalDividerDrivingResistance | None = None
    acquisition_budget: SignalDividerAcquisitionBudget | None = None
    power_limits: SignalDividerPowerLimits | None = None
    voltage_limits: SignalDividerVoltageLimits | None = None
    source_load_limits: SignalDividerSourceLoadLimits | None = None
    fault_limits: SignalDividerFaultLimits | None = None
    upper_clamp: SignalDividerUpperClamp | None = None
    lower_clamp: SignalDividerLowerClamp | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    basis: NonEmptyText

    @model_validator(mode="after")
    def mapped_topology_is_unique(self) -> SignalDividerRequirement:
        if self.lower_clamp is not None and (
            self.source_resistance is None
            or self.upper_resistor.maximum_tolerance_percent is None
            or self.lower_resistor.maximum_tolerance_percent is None
        ):
            raise ValueError(
                "Divider lower clamp screening requires source resistance and both tolerances"
            )
        if self.source_load_limits is not None and (
            self.source_resistance is None
            or self.upper_resistor.maximum_tolerance_percent is None
            or self.lower_resistor.maximum_tolerance_percent is None
        ):
            raise ValueError(
                "Divider source load screening requires source resistance and both tolerances"
            )
        if self.fault_limits is not None and (
            self.source_resistance is None
            or self.upper_resistor.maximum_tolerance_percent is None
            or self.lower_resistor.maximum_tolerance_percent is None
        ):
            raise ValueError(
                "Divider fault screening requires source resistance and both tolerances"
            )
        if self.upper_clamp is not None and (
            self.source_resistance is None
            or self.upper_resistor.maximum_tolerance_percent is None
            or self.lower_resistor.maximum_tolerance_percent is None
        ):
            raise ValueError(
                "Divider clamp screening requires source resistance and both tolerances"
            )
        if (self.power_limits is not None or self.voltage_limits is not None) and (
            self.source_resistance is None
            or self.upper_resistor.maximum_tolerance_percent is None
            or self.lower_resistor.maximum_tolerance_percent is None
        ):
            raise ValueError("Divider stress limits require source resistance and both tolerances")
        if self.acquisition_budget is not None and self.source_resistance is None:
            raise ValueError("Acquisition budget requires an explicit source resistance bound")
        if (self.driving_resistance is not None or self.acquisition_budget is not None) and (
            self.upper_resistor.maximum_tolerance_percent is None
            or self.lower_resistor.maximum_tolerance_percent is None
        ):
            raise ValueError(
                "Driving resistance and acquisition require both resistor tolerance bounds"
            )
        if self.driving_resistance is not None and self.source_resistance is None:
            raise ValueError("Driving resistance requires an explicit source resistance bound")
        if (
            self.receiver_pin.count(".") != 1
            or self.receiver_pin.rsplit(".", 1)[0].casefold() != self.receiver_reference.casefold()
        ):
            raise ValueError("Signal-divider receiver pin must belong to its declared component")
        components = (
            self.receiver_reference,
            self.upper_resistor.reference,
            self.lower_resistor.reference,
        )
        if len({reference.casefold() for reference in components}) != len(components):
            raise ValueError("Signal-divider receiver and resistor references must be unique")
        pins = (
            self.receiver_pin,
            self.upper_resistor.divider_pin,
            self.upper_resistor.outer_pin,
            self.lower_resistor.divider_pin,
            self.lower_resistor.outer_pin,
        )
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Signal-divider mapped pins must be unique")
        nets = (self.source_net, self.input_net, self.reference_net)
        if len({net.casefold() for net in nets}) != len(nets):
            raise ValueError("Signal-divider source, input, and reference nets must differ")
        for minimum, maximum, description in (
            (self.minimum_source_voltage_v, self.maximum_source_voltage_v, "source"),
            (self.minimum_input_voltage_v, self.maximum_input_voltage_v, "input"),
        ):
            if minimum > maximum:
                raise ValueError(f"Signal-divider {description} voltage range is reversed")
        if self.minimum_source_voltage_v < 0 or self.minimum_input_voltage_v < 0:
            raise ValueError("This signal-divider check supports non-negative voltage ranges only")
        if self.upper_resistor.outer_pin.casefold() == self.lower_resistor.outer_pin.casefold():
            raise ValueError("Signal-divider outer resistor pins must terminate on separate nets")
        upper_has_tolerance = self.upper_resistor.maximum_tolerance_percent is not None
        lower_has_tolerance = self.lower_resistor.maximum_tolerance_percent is not None
        if upper_has_tolerance != lower_has_tolerance:
            raise ValueError(
                "Both signal-divider resistor tolerance bounds must be supplied together"
            )
        return self


class SignalDividerMap(StrictModel):
    """Project-owned scope for deterministic single-ended input-divider checks."""

    basis: NonEmptyText
    dividers: Annotated[tuple[SignalDividerRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_dividers_and_components(self) -> SignalDividerMap:
        if len({item.id.casefold() for item in self.dividers}) != len(self.dividers):
            raise ValueError("Signal-divider IDs must be unique")
        components = [
            reference.casefold()
            for item in self.dividers
            for reference in (
                item.receiver_reference,
                item.upper_resistor.reference,
                item.lower_resistor.reference,
            )
        ]
        if len(set(components)) != len(components):
            raise ValueError("A component can belong to only one signal-divider map")
        return self
