"""Typed requests for release-candidate operations."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import model_validator

from .model_primitives import GitCommit, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .release_contract_models import EvidenceFile, ReleaseVariant
from .release_model_types import ReleaseClass
from .source_state_models import SourceState


class ReleasePreparationRequest(StrictModel):
    """Select the reviewed project scope and execution inputs for one candidate."""

    release_id: Identifier
    project_ids: tuple[Identifier, ...] = ()
    variants: tuple[ReleaseVariant, ...] = ()
    release_class: ReleaseClass = ReleaseClass.ENGINEERING_REVIEW
    cli: str | None = None
    portable: Path | None = None
    ngspice: str = "ngspice"
    expected_source_commit: GitCommit | None = None


class ReleasePreparationFailureReceipt(StrictModel):
    """Source-bound disposition of generated files left by a failed preparation."""

    schema_version: Literal["1", "2", "3"] = "3"
    lane: Literal["RELEASE_PREPARATION_FAILURE"] = "RELEASE_PREPARATION_FAILURE"
    status: Literal["ERROR"] = "ERROR"
    release_id: Identifier
    request: ReleasePreparationRequest | None = None
    selected_project_ids: tuple[Identifier, ...] | None = None
    source: SourceState
    output: RepositoryPath
    failure: NonEmptyText
    retained_outputs: tuple[EvidenceFile, ...] = ()
    retained_output_inventory_complete: bool
    retained_output_inventory_stable: bool | None = None

    @model_validator(mode="after")
    def retained_files_belong_to_output(self) -> ReleasePreparationFailureReceipt:
        expected_output = f"build/releases/{self.release_id}"
        if self.output != expected_output:
            raise ValueError("Preparation failure output must match its release ID")
        if self.source.commit is None or not self.source.clean:
            raise ValueError("Preparation failure receipt needs the captured clean source")
        if self.schema_version == "1":
            if self.request is not None or self.selected_project_ids is not None:
                raise ValueError(
                    "Legacy preparation failure receipts cannot contain a request scope"
                )
            if self.retained_output_inventory_stable is not None:
                raise ValueError(
                    "Preparation failure receipt v1 cannot declare inventory stability"
                )
        elif self.schema_version == "2":
            if self.retained_output_inventory_stable is not None:
                raise ValueError(
                    "Preparation failure receipt v2 cannot declare inventory stability"
                )
            self._validate_request_scope()
        else:
            if self.retained_output_inventory_stable is None:
                raise ValueError("Preparation failure receipt v3 requires inventory stability")
            if (
                not self.retained_output_inventory_stable
                and self.retained_output_inventory_complete
            ):
                raise ValueError("Unstable retained output inventory cannot be complete")
            self._validate_request_scope()
        prefix = f"{self.output}/"
        paths = tuple(item.path for item in self.retained_outputs)
        if len(paths) != len(set(paths)):
            raise ValueError("Preparation failure output inventory contains duplicate paths")
        if any(
            not path.startswith(prefix) or path == f"{prefix}preparation-failure.json"
            for path in paths
        ):
            raise ValueError("Preparation failure output inventory must stay inside its output")
        return self

    def _validate_request_scope(self) -> None:
        if self.request is None or self.selected_project_ids is None:
            raise ValueError(
                f"Preparation failure receipt v{self.schema_version} requires its request and selected projects"
            )
        if self.request.release_id != self.release_id:
            raise ValueError("Preparation failure request must match its release ID")
        if (
            self.request.expected_source_commit is not None
            and self.request.expected_source_commit != self.source.commit
        ):
            raise ValueError("Preparation failure request commit must match its captured source")
        if not self.selected_project_ids:
            raise ValueError(
                f"Preparation failure receipt v{self.schema_version} requires a selected project scope"
            )
        if len(self.selected_project_ids) != len(set(self.selected_project_ids)):
            raise ValueError("Preparation failure selected projects must be unique")
        if not set(self.request.project_ids).issubset(self.selected_project_ids):
            raise ValueError("Preparation failure selected scope omits a requested project")
