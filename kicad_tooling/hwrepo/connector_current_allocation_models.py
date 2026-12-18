"""Project-authored simultaneous current allocations for parallel contacts."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import (
    ElectricalPositive,
    Identifier,
    NonEmptyText,
    NonNegativeMeasure,
    StrictModel,
)


class ConnectorContactAllocation(StrictModel):
    """Current magnitude assigned to one contact at a reviewed operating point."""

    contact_id: Identifier
    current_a: NonNegativeMeasure


class ConnectorCurrentAllocation(StrictModel):
    """One simultaneous operating point; its basis must establish current sharing."""

    basis: NonEmptyText
    contacts: Annotated[tuple[ConnectorContactAllocation, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_contacts(self) -> ConnectorCurrentAllocation:
        ids = [contact.contact_id.casefold() for contact in self.contacts]
        if len(set(ids)) != len(ids):
            raise ValueError("Allocated contact IDs must be unique")
        return self


class ConnectorOpenContactScenario(StrictModel):
    """Reviewed surviving-contact allocation after one specified contact opens."""

    open_contact_id: Identifier
    required_current_a: ElectricalPositive
    basis: NonEmptyText
    allocation: ConnectorCurrentAllocation
    load_shedding_basis: NonEmptyText | None = None


class ConnectorMultipleOpenScenario(StrictModel):
    """Reviewed allocation after a specified set of contacts opens."""

    open_contact_ids: Annotated[tuple[Identifier, ...], Field(min_length=2)]
    required_current_a: ElectricalPositive
    basis: NonEmptyText
    allocation: ConnectorCurrentAllocation
    load_shedding_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def unique_open_contacts(self) -> ConnectorMultipleOpenScenario:
        if len({item.casefold() for item in self.open_contact_ids}) != len(self.open_contact_ids):
            raise ValueError("Multiple-open contact IDs must be unique")
        return self
