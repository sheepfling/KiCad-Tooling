"""PCB return evidence is restricted to validated exact native versions."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.pcb_return_native_versions import PCB_RETURN_NATIVE_VERSIONS
from kicad_tooling.hwrepo.pcb_return_path_capture import capture_native_pcb_connectivity
from kicad_tooling.hwrepo.pcb_return_path_checks import pcb_return_path_checks
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from tests.design_lint_fixtures.pcb_return_paths import BOARD, IMAGE, PROBE, domain, pad, snapshot
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5", "10.0.6", "10.1.0"))
def test_return_evidence_requires_validated_exact_version(version: str) -> None:
    spec = PcbReturnPathsAnalysis(basis="Synthetic", domains=(domain(),))
    observed = snapshot((pad("J1.7"), pad("J2.7"))).model_copy(update={"kicad_version": version})
    checks = {
        c.id: c.status
        for c in pcb_return_path_checks(
            spec,
            observed,
            board_sha256=BOARD,
            kicad_version=version,
            image=IMAGE,
            probe_sha256=PROBE,
        )
    }
    assert checks["pcb-return-paths/evidence/KiCad-version"] == (
        "PASS" if version in PCB_RETURN_NATIVE_VERSIONS else "FAIL"
    )
    assert checks["pcb-return-paths/pwm-return/connectivity"] == (
        "FAIL" if version in PCB_RETURN_NATIVE_VERSIONS else "NOT_RUN"
    )


def test_capture_rejects_unvalidated_version_before_writing(tmp_path: Path) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    config = load_config(root, "projects/controller/project.json").model_copy(
        update={"kicad_version": "10.0.99"}
    )
    output = root / "build/unsupported"
    with pytest.raises(ValueError, match="validated exact KiCad version"):
        capture_native_pcb_connectivity(root, config, output)
    assert not output.exists()
