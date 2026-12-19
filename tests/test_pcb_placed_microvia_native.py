"""Exercise the placed microvia rule with pinned native snapshots."""

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_pcb_placed_microvia import placed_microvia_native_lane
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_PLACED_MICROVIA") != "1",
        reason="Pinned native placed microvia acceptance lane",
    ),
]


@pytest.mark.design_lint_rule(rule_id="pcb.placed_microvia_diameter_below_minimum")
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_placed_microvia_boundary(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), kicad_version=version, image=image
    )
    placed_microvia_native_lane(
        root, project="controller", image=image, log=HostedLog(root, version)
    )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_microvia_drill_below_minimum")
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_placed_microvia_drill_boundary(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), kicad_version=version, image=image
    )
    placed_microvia_native_lane(
        root, project="controller", image=image, log=HostedLog(root, version)
    )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_microvia_annular_below_minimum")
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_placed_microvia_annular_boundary(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), kicad_version=version, image=image
    )
    placed_microvia_native_lane(
        root, project="controller", image=image, log=HostedLog(root, version)
    )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_via_annular_below_minimum")
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_placed_via_annular_boundary(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), kicad_version=version, image=image
    )
    placed_microvia_native_lane(
        root, project="controller", image=image, log=HostedLog(root, version)
    )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_via_drill_below_minimum")
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_placed_via_drill_boundary(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), kicad_version=version, image=image
    )
    placed_microvia_native_lane(
        root, project="controller", image=image, log=HostedLog(root, version)
    )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_via_diameter_below_minimum")
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_placed_via_diameter_boundary(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), kicad_version=version, image=image
    )
    placed_microvia_native_lane(
        root, project="controller", image=image, log=HostedLog(root, version)
    )
