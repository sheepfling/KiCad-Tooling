"""Structured, privacy-minimal evidence for a reviewed cohort measurement."""

from typing import Literal

from pydantic import model_validator

from .cohort_measurement_identity import CohortRunIdentity
from .cohort_measurement_models import CohortMeasurement, CohortMutation, CohortUnit
from .model_primitives import Identifier, StrictModel


class CohortReviewEvidence(StrictModel):
    """Frozen observations used to produce a measurement summary."""

    schema_version: Literal["1"] = "1"
    measurement_id: Identifier
    run_identity: CohortRunIdentity
    units: tuple[CohortUnit, ...] = ()
    mutations: tuple[CohortMutation, ...] = ()

    @model_validator(mode="after")
    def unique_rows(self) -> "CohortReviewEvidence":
        for rows in (self.units, self.mutations):
            if len({row.id for row in rows}) != len(rows):
                raise ValueError("Review evidence row IDs must be unique within each class")
        return self

    def matches(self, record: CohortMeasurement) -> bool:
        """Require the recorded identity and every reviewed row to agree."""
        return (
            self.measurement_id == record.measurement_id
            and self.run_identity == record.run_identity
            and self.units == record.units
            and self.mutations == record.mutations
        )
