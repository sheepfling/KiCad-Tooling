"""Reviewed voltage drop and loss across a connector supply/return contact pair."""

from pydantic import Field, model_validator

from .electrical_report_models import ElectricalCheck
from .model_primitives import (
    ElectricalPositive,
    Identifier,
    NonEmptyText,
    NonNegativeMeasure,
    StrictModel,
)
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorLoopVoltageBudget(StrictModel):
    """Reviewed source voltage and minimum voltage at the load terminals."""

    minimum_source_voltage_v: ElectricalPositive
    minimum_load_voltage_v: ElectricalPositive
    basis: NonEmptyText
    maximum_external_loop_resistance_ohm: NonNegativeMeasure | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    external_resistance_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def resistance_requires_basis(self) -> "ConnectorLoopVoltageBudget":
        if (self.maximum_external_loop_resistance_ohm is None) != (
            self.external_resistance_basis is None
        ):
            raise ValueError("External loop resistance requires a reviewed bound and basis")
        return self


class ConnectorTotalLoopPowerBudget(StrictModel):
    """Reviewed dissipation limit for contacts and external wiring together."""

    maximum_total_power_w: ElectricalPositive
    maximum_external_resistance_ohm: NonNegativeMeasure
    basis: NonEmptyText


class ConnectorLoopLossLimit(StrictModel):
    """One simultaneous current through two independently identified contacts."""

    supply_contact_id: Identifier
    return_contact_id: Identifier
    maximum_loop_current_a: ElectricalPositive
    maximum_loop_drop_v: ElectricalPositive
    maximum_loop_power_w: ElectricalPositive
    basis: NonEmptyText
    voltage_budget: ConnectorLoopVoltageBudget | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    total_power_budget: ConnectorTotalLoopPowerBudget | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def distinct_contacts(self) -> "ConnectorLoopLossLimit":
        if self.supply_contact_id.casefold() == self.return_contact_id.casefold():
            raise ValueError("Connector loop requires distinct supply and return contacts")
        return self


def connector_loop_loss_checks(
    limit: ConnectorLoopLossLimit,
    supply_resistance_ohm: float,
    return_resistance_ohm: float,
    base: str,
    *,
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    """Bound total contact drop and dissipation using the reviewed loop current."""
    if not applicable:
        kinds = ["drop", "power"]
        if limit.voltage_budget:
            kinds.append("load-voltage")
        if limit.total_power_budget:
            kinds.append("total-power")
        return tuple(
            ElectricalCheck(
                id=f"{base}/{kind}",
                status="NOT_APPLICABLE",
                detail="Loop loss requires verified contact assignments and current bounds.",
            )
            for kind in kinds
        )
    current = exact_measure(limit.maximum_loop_current_a)
    resistance = exact_measure(supply_resistance_ohm) + exact_measure(return_resistance_ohm)
    results: list[ElectricalCheck] = []
    for kind, value, allowance, unit in (
        ("drop", current * resistance, limit.maximum_loop_drop_v, "V"),
        ("power", current * current * resistance, limit.maximum_loop_power_w, "W"),
    ):
        display = finite_fraction_display(value)
        results.append(
            ElectricalCheck(
                id=f"{base}/{kind}",
                status="PASS" if value <= exact_measure(allowance) else "FAIL",
                detail=(
                    f"Contact loop {limit.supply_contact_id} and {limit.return_contact_id}: "
                    f"{kind} {display if display is not None else 'above report range'} {unit} "
                    f"against {allowance:g} {unit}. Basis: {limit.basis}."
                ),
                observed=display,
                unit=unit,
            )
        )
    budget = limit.voltage_budget
    if budget is not None:
        external = exact_measure(budget.maximum_external_loop_resistance_ohm or 0)
        load_voltage = exact_measure(budget.minimum_source_voltage_v) - current * (
            resistance + external
        )
        display = finite_fraction_display(load_voltage)
        results.append(
            ElectricalCheck(
                id=f"{base}/load-voltage",
                status="PASS"
                if load_voltage >= exact_measure(budget.minimum_load_voltage_v)
                else "FAIL",
                detail=(
                    f"Conservative load voltage after the reviewed loop drops is "
                    f"{display if display is not None else 'outside report range'} V; "
                    f"required minimum {budget.minimum_load_voltage_v:g} V. Basis: {budget.basis}."
                    + (
                        f" External loop resistance: {budget.maximum_external_loop_resistance_ohm:g} Ω "
                        f"({budget.external_resistance_basis})."
                        if budget.maximum_external_loop_resistance_ohm is not None
                        else " External wiring resistance is excluded."
                    )
                ),
                observed=display,
                unit="V",
            )
        )
    total_budget = limit.total_power_budget
    if total_budget is not None:
        total_power = (
            current
            * current
            * (resistance + exact_measure(total_budget.maximum_external_resistance_ohm))
        )
        display = finite_fraction_display(total_power)
        results.append(
            ElectricalCheck(
                id=f"{base}/total-power",
                status="PASS"
                if total_power <= exact_measure(total_budget.maximum_total_power_w)
                else "FAIL",
                detail=(
                    f"Contact and external wiring dissipation is "
                    f"{display if display is not None else 'above report range'} W against "
                    f"{total_budget.maximum_total_power_w:g} W. Basis: {total_budget.basis}."
                ),
                observed=display,
                unit="W",
            )
        )
    return tuple(results)
