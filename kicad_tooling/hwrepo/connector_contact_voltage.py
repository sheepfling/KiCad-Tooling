"""Reviewed voltage limits for individual connector contacts."""

from typing import Annotated

from pydantic import Field, model_validator

from .control_input_models import ControlElectricalType
from .electrical_report_models import ElectricalCheck
from .model_primitives import (
    ElectricalPositive,
    NetName,
    NonEmptyText,
    NonNegativeMeasure,
    StrictModel,
)
from .rating_utilization import rating_utilization, utilization_text


class ConnectorContactVoltageLimit(StrictModel):
    """Maximum absolute contact voltage against a reviewed derated allowance."""

    reference_pin_number: NonEmptyText
    expected_reference_net: NetName
    rated_voltage_v: ElectricalPositive
    allowable_voltage_v: ElectricalPositive
    maximum_expected_voltage_v: NonNegativeMeasure
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    rating_basis: NonEmptyText
    conditions: NonEmptyText
    load_basis: NonEmptyText
    expected_reference_function: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    expected_reference_electrical_type: ControlElectricalType | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def allowance_within_rating(self) -> "ConnectorContactVoltageLimit":
        if self.allowable_voltage_v > self.rated_voltage_v:
            raise ValueError("Contact voltage allowance cannot exceed rated voltage")
        return self


def connector_contact_voltage_check(
    limit: ConnectorContactVoltageLimit,
    check_id: str,
    pin: str,
    *,
    assignment_issues: tuple[str, ...],
) -> ElectricalCheck:
    """Compare exact decimal bounds only when the contact identity is established."""
    if assignment_issues:
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail=f"{pin} voltage reference: {'; '.join(assignment_issues)}.",
        )
    utilization, passed = rating_utilization(
        limit.maximum_expected_voltage_v,
        limit.allowable_voltage_v,
        limit.maximum_utilization_fraction,
    )
    return ElectricalCheck(
        id=check_id,
        status="PASS" if passed else "FAIL",
        detail=(
            f"{pin} maximum reviewed voltage {limit.maximum_expected_voltage_v:g} V "
            f"uses {utilization_text(utilization)} of {limit.allowable_voltage_v:g} V; "
            f"limit {limit.maximum_utilization_fraction:g}; "
            f"rated {limit.rated_voltage_v:g} V ({limit.rating_basis}); "
            f"conditions: {limit.conditions}; load basis: {limit.load_basis}."
        ),
        observed=utilization,
        unit="fraction",
    )
