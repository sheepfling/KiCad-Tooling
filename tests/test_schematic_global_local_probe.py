"""Inspect native local/global net naming on the pinned toolchains."""

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_schematic_global_local_probe import global_local_probe
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)
from tests.test_schematic_mixed_label_scope import FIXTURES, _evidence

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_GLOBAL_LOCAL_PROBE") != "1", reason="Native probe"
)
@pytest.mark.parametrize(
    "project,version", (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_global_local_name_probe(tmp_path: Path, project: str, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    names = global_local_probe(
        root, project=project, image=image, log=HostedLog(root, f"global-local-{project}")
    )
    assert names["global-local-name-fault"] == ("DATA",)
    assert names["global-local-name-control"] == ("DATA", "LOCAL_DATA")
    assert len(_evidence((FIXTURES / "fault.kicad_sch").read_bytes())) == 1
    assert not _evidence((FIXTURES / "control.kicad_sch").read_bytes())
