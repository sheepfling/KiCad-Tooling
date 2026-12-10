"""Typed inputs for the selected-project portable policy lane."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .command_evidence_models import (
    CommandEvidenceInventory,
    freeze_command_evidence_inventory,
)
from .governance_lint_models import GovernanceLintReport
from .model_primitives import Identifier, NonEmptyText, StrictModel
from .product_models import ProductPolicyReport
from .report_status import require_pass_fail_status_matches_issues
from .repository_policy_models import RepositoryPolicyReport
from .source_state_models import (
    CheckoutInputCaptureComparison,
    CheckoutInputCaptureComparisonStatus,
)


class ProjectStaticPipelineRequest(StrictModel):
    """Selected project scope and bounded worker count for portable checks."""

    scope: Literal["project_static"] = "project_static"
    project_ids: tuple[Identifier, ...]
    workers: Annotated[int, Field(ge=1)] = 1


class GenerationReport(StrictModel):
    status: Literal["PASS", "FAIL"]
    issues: tuple[NonEmptyText, ...]

    @model_validator(mode="after")
    def validate_status_against_issues(self) -> GenerationReport:
        require_pass_fail_status_matches_issues(self.status, self.issues, "generation")
        return self


class ProjectTestsReport(StrictModel):
    status: Literal["PASS", "FAIL"]
    commands: CommandEvidenceInventory
    execution_state: Literal["EXECUTED", "NOT_RUN"] = "NOT_RUN"

    @model_validator(mode="after")
    def freeze_commands_and_classify_execution(self) -> ProjectTestsReport:
        object.__setattr__(
            self,
            "commands",
            freeze_command_evidence_inventory(self.commands),
        )
        expected_state = "EXECUTED" if self.commands else "NOT_RUN"
        if "execution_state" not in self.model_fields_set:
            object.__setattr__(self, "execution_state", expected_state)
        elif self.execution_state != expected_state:
            raise ValueError(
                "Project-test execution_state must match the retained command inventory"
            )
        return self


class ProjectStaticPipelineReport(StrictModel):
    """Fast local policy result for explicitly selected design projects."""

    status: Literal["PASS", "FAIL"]
    scope: Literal["project_static"] = "project_static"
    build_authorized: Literal[False] = False
    projects: tuple[Identifier, ...]
    registry: GovernanceLintReport
    repository: RepositoryPolicyReport
    product: ProductPolicyReport
    generation: GenerationReport
    project_tests: ProjectTestsReport
    source_capture: CheckoutInputCaptureComparison | None = None

    @model_validator(mode="after")
    def status_matches_retained_evidence(self) -> ProjectStaticPipelineReport:
        if self.status == "FAIL" and self.source_capture is None:
            # Legacy reports without capture cannot replay the aggregate status.
            return self
        stages = (
            ("governance", self.registry.status),
            ("repository", self.repository.status),
            ("product", self.product.status),
            ("generation", self.generation.status),
            ("project tests", self.project_tests.status),
        )
        unfinished = tuple(name for name, status in stages if status != "PASS")
        if self.status == "PASS" and unfinished:
            raise ValueError(
                "Project static pipeline cannot pass with non-PASS stages: " + ", ".join(unfinished)
            )
        if self.source_capture is None:
            # Older serialized reports did not retain the checkout comparison.
            return self
        stable = self.source_capture.status == CheckoutInputCaptureComparisonStatus.STABLE
        if self.status == "PASS" and not stable:
            raise ValueError("Project static pipeline cannot pass without stable checkout inputs")
        if self.status == "FAIL" and not unfinished and stable:
            raise ValueError(
                "Project static pipeline must pass when all stages pass and checkout inputs are stable"
            )
        return self
