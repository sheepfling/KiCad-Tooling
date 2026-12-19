"""Typed project-authored connector contact current rating contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .connector_contact_loss import ConnectorContactLossLimit
from .connector_contact_pulse import ConnectorContactPulseLimit
from .connector_contact_pulse_loss import ConnectorPulseLossLimit
from .connector_contact_repetition import ConnectorContactRepetitionLimit
from .connector_contact_thermal import ConnectorContactThermalLimit
from .connector_contact_voltage import ConnectorContactVoltageLimit
from .connector_current_allocation_models import (
    ConnectorCurrentAllocation,
    ConnectorMultipleOpenScenario,
    ConnectorOpenContactScenario,
)
from .connector_current_derating import ConnectorCurrentDerating
from .connector_fuse_withstand import ConnectorFuseWithstand
from .connector_loaded_contact_models import ConnectorLoadedContactPopulation
from .connector_loop_loss import ConnectorLoopLossLimit
from .connector_periodic_thermal import ConnectorPeriodicThermalBudget
from .connector_pulse_thermal import ConnectorPulseThermalBudget
from .control_input_models import ControlElectricalType
from .model_primitives import (
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeMeasure,
    StrictModel,
)


class ConnectorContactCurrentRequirement(StrictModel):
    """One exact connector contact's sourced rating and authored current load."""

    id: Identifier
    pin_number: NonEmptyText
    expected_function: NonEmptyText
    expected_electrical_type: ControlElectricalType | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    expected_net: NetName
    rated_current_a: ElectricalPositive
    derated_allowable_current_a: ElectricalPositive
    maximum_expected_current_a: NonNegativeMeasure
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    rating_source: NonEmptyText
    rating_conditions: NonEmptyText
    derating_basis: NonEmptyText
    load_basis: NonEmptyText
    voltage_limit: ConnectorContactVoltageLimit | None = None
    loss_limit: ConnectorContactLossLimit | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    thermal_limit: ConnectorContactThermalLimit | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    pulse_limit: ConnectorContactPulseLimit | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    pulse_loss_limit: ConnectorPulseLossLimit | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    fuse_withstand: ConnectorFuseWithstand | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    current_derating: ConnectorCurrentDerating | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    pulse_thermal_budget: ConnectorPulseThermalBudget | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    periodic_thermal_budget: ConnectorPeriodicThermalBudget | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    repetition_limit: ConnectorContactRepetitionLimit | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def dependent_limits_require_inputs(self) -> ConnectorContactCurrentRequirement:
        if (
            self.current_derating is not None
            and self.current_derating.thermal_reference == "contact-peak"
            and (self.pulse_thermal_budget is None)
        ):
            raise ValueError("Contact peak derating requires a pulse thermal budget")
        if (
            self.current_derating is not None
            and self.current_derating.thermal_reference in {"ambient", "contact"}
            and (self.thermal_limit is None or self.loss_limit is None)
        ):
            raise ValueError("Contact derating thermal reference requires a thermal limit and loss")
        if self.pulse_thermal_budget is not None and (
            self.pulse_thermal_budget.initial_thermal_reference is not None
            and self.thermal_limit is None
        ):
            raise ValueError("Steady-state initial temperature requires a contact thermal limit")
        if self.periodic_thermal_budget is not None and (
            self.pulse_thermal_budget is None or self.repetition_limit is None
        ):
            raise ValueError(
                "Periodic contact thermal budget requires temperature and repetition limits"
            )
        if (
            self.current_derating is not None
            and self.current_derating.thermal_reference in {"ambient", "contact"}
            and (self.thermal_limit is None or self.loss_limit is None)
        ):
            raise ValueError("Contact derating thermal reference requires a thermal limit and loss")
        if self.pulse_thermal_budget is not None and (
            self.loss_limit is None or self.pulse_limit is None
        ):
            raise ValueError("Contact pulse thermal budget requires reviewed loss and pulse limits")
        if self.thermal_limit is not None and self.loss_limit is None:
            raise ValueError("Contact thermal check requires a reviewed resistance limit")
        if self.pulse_loss_limit is not None and self.pulse_limit is None:
            raise ValueError("Contact pulse loss requires a reviewed pulse limit")
        if self.repetition_limit is not None and self.pulse_limit is None:
            raise ValueError("Contact repetition requires a reviewed pulse limit")
        return self

    @model_validator(mode="after")
    def distinct_voltage_nets(self) -> ConnectorContactCurrentRequirement:
        if (
            self.voltage_limit is not None
            and self.voltage_limit.expected_reference_net == self.expected_net
        ):
            raise ValueError("Contact voltage reference must use a distinct net")
        return self

    @model_validator(mode="after")
    def allowable_contact_current_within_rating(self) -> ConnectorContactCurrentRequirement:
        if self.derated_allowable_current_a > self.rated_current_a:
            raise ValueError(
                "Derated allowable current cannot exceed the source-rated contact current"
            )
        return self


class ConnectorContactGroupCurrentLimit(StrictModel):
    """Reviewed aggregate limit for the sum of selected contact current bounds."""

    id: Identifier
    contact_ids: Annotated[tuple[Identifier, ...], Field(min_length=2)]
    rated_total_current_a: ElectricalPositive
    allowable_total_current_a: ElectricalPositive
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    rating_source: NonEmptyText
    rating_conditions: NonEmptyText
    derating_basis: NonEmptyText
    load_basis: NonEmptyText
    required_parallel_current_a: ElectricalPositive | None = None
    parallel_current_basis: NonEmptyText | None = None
    parallel_allocation: ConnectorCurrentAllocation | None = None
    open_contact_scenarios: tuple[ConnectorOpenContactScenario, ...] = ()
    require_all_single_open_scenarios: bool = False
    require_single_open_capacity: bool = False
    open_contact_capacity_loss_count: Annotated[int, Field(ge=2)] | None = None
    multiple_open_scenarios: tuple[ConnectorMultipleOpenScenario, ...] = ()
    required_multiple_open_scenario_size: Annotated[int, Field(ge=2)] | None = None

    @model_validator(mode="after")
    def unique_contacts(self) -> ConnectorContactGroupCurrentLimit:
        if (self.required_parallel_current_a is None) != (self.parallel_current_basis is None):
            raise ValueError("Parallel current and its reviewed basis must be supplied together")
        if (
            self.parallel_allocation is not None
            or self.open_contact_scenarios
            or self.require_all_single_open_scenarios
            or self.require_single_open_capacity
            or self.open_contact_capacity_loss_count is not None
            or self.multiple_open_scenarios
            or self.required_multiple_open_scenario_size is not None
        ) and self.required_parallel_current_a is None:
            raise ValueError("Parallel allocation requires an authored parallel demand")
        if (
            self.open_contact_capacity_loss_count is not None
            and self.open_contact_capacity_loss_count >= len(self.contact_ids)
        ):
            raise ValueError("Open-contact capacity must leave at least one surviving contact")
        if (
            self.required_multiple_open_scenario_size is not None
            and self.required_multiple_open_scenario_size >= len(self.contact_ids)
        ):
            raise ValueError("Required multiple-open scenarios must leave a surviving contact")
        if self.parallel_allocation is not None:
            allocated = {item.contact_id.casefold() for item in self.parallel_allocation.contacts}
            if allocated != {item.casefold() for item in self.contact_ids}:
                raise ValueError("Parallel allocation must cover exactly the group contacts")
        members = {item.casefold() for item in self.contact_ids}
        open_sets: set[frozenset[str]] = set()
        for multiple in self.multiple_open_scenarios:
            lost = frozenset(item.casefold() for item in multiple.open_contact_ids)
            survivors = {item.contact_id.casefold() for item in multiple.allocation.contacts}
            if not lost < members or lost in open_sets or survivors != members - lost:
                raise ValueError(
                    "Multiple-open scenarios require distinct loss sets and exact surviving contacts"
                )
            if (
                self.required_parallel_current_a is not None
                and multiple.required_current_a < self.required_parallel_current_a
                and multiple.load_shedding_basis is None
            ):
                raise ValueError("Reduced multiple-open demand requires a load-shedding basis")
            open_sets.add(lost)
        opened: set[str] = set()
        for scenario in self.open_contact_scenarios:
            if (
                self.required_parallel_current_a is not None
                and scenario.required_current_a < self.required_parallel_current_a
                and scenario.load_shedding_basis is None
            ):
                raise ValueError("Reduced open-contact demand requires a load-shedding basis")
            key = scenario.open_contact_id.casefold()
            if key not in members or key in opened:
                raise ValueError("Open-contact scenarios must identify distinct group contacts")
            opened.add(key)
            survivors = {item.contact_id.casefold() for item in scenario.allocation.contacts}
            if survivors != members - {key}:
                raise ValueError(
                    "Open-contact allocation must cover exactly the surviving contacts"
                )
        if self.allowable_total_current_a > self.rated_total_current_a:
            raise ValueError("Allowable group current cannot exceed the source-rated total current")
        if len({item.casefold() for item in self.contact_ids}) != len(self.contact_ids):
            raise ValueError("Current group contact IDs must be unique")
        return self


class ConnectorContactRatingRequirement(StrictModel):
    """Exact native connector identity and one or more authored contact limits."""

    id: Identifier
    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    native_pin_numbers: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    contacts: Annotated[tuple[ConnectorContactCurrentRequirement, ...], Field(min_length=1)]
    current_groups: tuple[ConnectorContactGroupCurrentLimit, ...] = ()
    loop_loss_limits: tuple[ConnectorLoopLossLimit, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    loaded_contact_populations: tuple[ConnectorLoadedContactPopulation, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def exact_connector_pin_inventory(self) -> ConnectorContactRatingRequirement:
        if len(set(self.native_pin_numbers)) != len(self.native_pin_numbers):
            raise ValueError("Connector contact rating pin inventory must be unique")
        if len({contact.id.casefold() for contact in self.contacts}) != len(self.contacts):
            raise ValueError("Connector contact rating IDs must be unique per connector")
        contact_pins = [contact.pin_number for contact in self.contacts]
        if len(set(contact_pins)) != len(contact_pins):
            raise ValueError("A connector pin may have only one contact current requirement")
        inventory = set(self.native_pin_numbers)
        for contact in self.contacts:
            limit = contact.voltage_limit
            if limit is not None and (
                limit.reference_pin_number not in inventory
                or limit.reference_pin_number == contact.pin_number
            ):
                raise ValueError(
                    "Contact voltage reference must be a distinct native connector pin"
                )
        if any(pin not in inventory for pin in contact_pins):
            raise ValueError("Rated connector contacts must be in the exact native pin inventory")
        group_ids = [group.id.casefold() for group in self.current_groups]
        if len(set(group_ids)) != len(group_ids):
            raise ValueError("Connector current group IDs must be unique")
        contacts = {contact.id.casefold() for contact in self.contacts}
        populations = self.loaded_contact_populations
        if len({p.id.casefold() for p in populations}) != len(populations):
            raise ValueError("Loaded-contact population IDs must be unique")
        if any(id_.casefold() not in contacts for p in populations for id_ in p.contact_ids):
            raise ValueError("Loaded-contact populations must reference declared contact IDs")
        if populations:
            covered = {id_.casefold() for p in populations for id_ in p.contact_ids}
            if any(
                c.maximum_expected_current_a > 0 and c.id.casefold() not in covered
                for c in self.contacts
            ):
                raise ValueError(
                    "Loaded-contact populations must cover every contact with nonzero load"
                )
        if any(
            limit.maximum_loaded_contacts > len(self.native_pin_numbers)
            for p in populations
            for limit in p.limits
        ):
            raise ValueError("Loaded-contact limits cannot exceed the native pin inventory")
        if any(
            contact.casefold() not in contacts
            for group in self.current_groups
            for contact in group.contact_ids
        ):
            raise ValueError("Current groups must reference declared contact IDs")
        by_id = {contact.id.casefold(): contact for contact in self.contacts}
        loop_pairs: set[frozenset[str]] = set()
        for loop in self.loop_loss_limits:
            pair = (loop.supply_contact_id.casefold(), loop.return_contact_id.casefold())
            scope = frozenset(pair)
            if scope in loop_pairs or any(id_ not in by_id for id_ in pair):
                raise ValueError("Connector loop contacts must be unique declared contact pairs")
            supply, return_contact = (by_id[id_] for id_ in pair)
            if (
                supply.loss_limit is None
                or return_contact.loss_limit is None
                or supply.expected_net == return_contact.expected_net
                or loop.maximum_loop_current_a > supply.maximum_expected_current_a
                or loop.maximum_loop_current_a > return_contact.maximum_expected_current_a
            ):
                raise ValueError(
                    "Connector loop requires distinct nets, reviewed resistances and sufficient contact current bounds"
                )
            loop_pairs.add(scope)
        for group in self.current_groups:
            if (
                group.required_parallel_current_a is not None
                and len({by_id[contact.casefold()].expected_net for contact in group.contact_ids})
                != 1
            ):
                raise ValueError("Parallel current group contacts must share one exact net")
        return self


class ConnectorContactRatingAnalysis(StrictModel):
    """Project-owned comparison of per-contact current to reviewed connector ratings."""

    mode: Literal["required"] = "required"
    basis: NonEmptyText
    requirements: Annotated[tuple[ConnectorContactRatingRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_connectors(self) -> ConnectorContactRatingAnalysis:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Connector contact rating requirement IDs must be unique")
        if len({item.reference.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Each connector may have one contact rating requirement")
        return self
