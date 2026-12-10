"""Combined verification must preserve a failed electrical analysis result."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import (
    CheckAllSummary,
    ElectricalAnalysisReport,
    ElectricalCheck,
)
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from kicad_tooling.verify import verify
from tests.electrical_simulation_support import ISLAND, NA, PROJECT, install_fixture
from tests.support import commit_test_baseline
from tests.verify_support import (
    create_reference_project,
    native_summary,
    runner_environment,
    write_passing_validation_summary,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.template_checkout]


def test_combined_verification_cannot_pass_a_failed_electrical_lane(
    tmp_path: Path,
) -> None:
    root = create_reference_project(tmp_path / "repository")
    commit_test_baseline(root)
    contract = install_fixture(root).model_copy(update={"power": NA, "high_frequency": NA})
    write_model(root / ISLAND / "tests/electrical.json", contract)
    failed = ElectricalAnalysisReport(
        project_id=PROJECT,
        status="FAIL",
        run_directory=str(root / "build/simulation"),
        checks=(ElectricalCheck(id="grounding", status="FAIL", detail="Missing pin U1.2"),),
    )

    def passing_native(
        native_root: Path,
        request: NativeProjectCheckRequest,
        *,
        project_configuration_sources: ProjectConfigurationSources,
    ) -> CheckAllSummary:
        write_passing_validation_summary(
            native_root,
            request.output,
            project_configuration_sources,
        )
        return native_summary()

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification_native.run_native_project_check",
            side_effect=passing_native,
        ),
        patch(
            "kicad_tooling.hwrepo.design_lint_project_inspection.inspect_design_lint_request",
            return_value=DesignLintReport.model_construct(status="PASS", project_id=PROJECT),
        ),
        patch(
            "kicad_tooling.hwrepo.electrical_runner.analyze_request", return_value=failed
        ) as simulation,
    ):
        result = verify(
            root, PROJECT, depth="electrical", runner="local", ngspice="approved-ngspice"
        )

    assert result.status == "FAIL"
    assert result.electrical == failed
    request = simulation.call_args.args[1]
    assert request.ngspice == "approved-ngspice"
    assert request.runner_mode == "local"
    assert "electrical" in result.next_actions[0]
