"""Typed report for the repository-wide static policy pipeline."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .command_evidence_models import CommandEvidence
from .documentation_models import DocumentationPolicyReport
from .governance_lint_models import GovernanceLintReport
from .model_primitives import NonEmptyText, StrictModel
from .product_models import ProductPolicyReport
from .project_static_pipeline_models import GenerationReport, ProjectTestsReport
from .repository_policy_models import RepositoryPolicyReport
from .source_state_models import SourceState, SourceStateCaptureComparison


class RepositoryStaticPipelineRequest(StrictModel):
    """Run full-repository portable checks with a bounded project-test worker count."""

    scope: Literal["repository_static"] = "repository_static"
    workers: Annotated[int, Field(ge=1)] = 1


class StaticPipelineReport(StrictModel):
    status: Literal["PASS", "FAIL"]
    source: SourceState | None = None
    source_capture: SourceStateCaptureComparison | None = None
    scope: Literal["static_only", "repository_static"] = "static_only"
    tooling_version: NonEmptyText | None = None
    build_authorized: Literal[False] = False
    registry: GovernanceLintReport
    repository: RepositoryPolicyReport
    documentation: DocumentationPolicyReport
    rumdl: CommandEvidence
    mdrepo: CommandEvidence
    product: ProductPolicyReport
    generation: GenerationReport
    ruff: CommandEvidence | None = None
    pyright: CommandEvidence | None = None
    unit_tests: CommandEvidence | None = None
    project_tests: ProjectTestsReport

    @model_validator(mode="after")
    def explicit_tooling_boundary(self) -> StaticPipelineReport:
        if self.scope == "static_only" and any(
            command is None for command in (self.ruff, self.pyright, self.unit_tests)
        ):
            raise ValueError("Legacy full reports require all tooling quality commands")
        if self.scope == "repository_static" and self.tooling_version is None:
            raise ValueError(
                "Project repository reports must identify the installed tooling version"
            )
        if self.scope == "repository_static" and self.source_capture is not None:
            if self.source_capture.status == "STABLE" and self.source is None:
                raise ValueError("Stable repository source capture requires its source identity")
            if (
                self.source_capture.status == "STABLE"
                and self.source != self.source_capture.before.source
            ):
                raise ValueError(
                    "Stable repository source capture identity must match the report source"
                )
            if self.status == "PASS" and self.source_capture.status != "STABLE":
                raise ValueError("Repository pipeline cannot pass without stable source capture")
            evidence_passes = (
                self.registry.status == "PASS"
                and self.repository.status == "PASS"
                and self.documentation.status == "PASS"
                and self.rumdl.returncode == 0
                and self.mdrepo.returncode == 0
                and self.product.status == "PASS"
                and self.generation.status == "PASS"
                and self.project_tests.status == "PASS"
                and self.source_capture.status == "STABLE"
            )
            if (self.status == "PASS") != evidence_passes:
                raise ValueError(
                    "Repository pipeline status must match all retained stage, command, "
                    "and stable source evidence"
                )
        return self
