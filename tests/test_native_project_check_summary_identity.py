"""Bind aggregate native-check receipts to their per-project summary bytes."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.governance_lint_models import GovernanceLintReport
from kicad_tooling.hwrepo.native_project_check import run_native_project_check
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.native_project_validation_models import (
    NativeProjectValidationRequest,
    ValidationSummary,
)
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from kicad_tooling.hwrepo.project_models import ProjectKind, ProjectRecord
from kicad_tooling.hwrepo.repository_policy_models import RepositoryPolicyReport

pytestmark = pytest.mark.architecture


def test_native_check_records_the_digest_of_each_written_project_summary(
    tmp_path: Path,
) -> None:
    summary_bytes = b'{"status":"PASS"}\n'

    def validate_project(
        _root: Path,
        request: NativeProjectValidationRequest,
        *,
        project_configuration_sources: ProjectConfigurationSources | None = None,
    ) -> ValidationSummary:
        del project_configuration_sources
        summary_path = request.output / "summary.json"
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_bytes(summary_bytes)
        return ValidationSummary.model_construct(status="PASS")

    outputs = tmp_path / "build/native-check"
    request = NativeProjectCheckRequest(output=outputs, project_ids=("controller",))
    project = ProjectRecord.model_construct(
        id="controller",
        kind=ProjectKind.PCB,
        config="projects/controller/project.json",
    )
    with (
        patch(
            "kicad_tooling.hwrepo.native_project_check.lint",
            return_value=GovernanceLintReport(projects=("controller",), issues=(), status="PASS"),
        ),
        patch(
            "kicad_tooling.hwrepo.native_project_check.check_repository",
            return_value=RepositoryPolicyReport(status="PASS", issues=()),
        ),
        patch(
            "kicad_tooling.hwrepo.native_project_check.check_product",
            return_value=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        ),
        patch(
            "kicad_tooling.hwrepo.native_project_check.selected_projects",
            return_value=(project,),
        ),
        patch(
            "kicad_tooling.hwrepo.native_project_check.capture_project_configuration_by_manifest",
            return_value=None,
        ),
        patch("kicad_tooling.hwrepo.native_project_check.load_config", return_value=None),
        patch(
            "kicad_tooling.hwrepo.native_project_check.validate_project",
            side_effect=validate_project,
        ),
    ):
        report = run_native_project_check(tmp_path, request)

    summary_path = outputs / "controller/summary.json"
    assert report.schema_version == "2"
    assert report.projects[0].summary == "controller/summary.json"
    assert report.projects[0].summary_sha256 == digest(summary_path)
