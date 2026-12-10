"""Opt-in pinned KiCad acceptance for project-owned synthetic clearance cases."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.assembly_clearance import build_assembly_clearance
from kicad_tooling.hwrepo.assembly_clearance_models import (
    AssemblyClearanceContract,
    AssemblyClearanceReport,
    AssemblyFreeSpaceBox,
)
from kicad_tooling.hwrepo.assembly_review_models import (
    AssemblyPlacement,
    AssemblyPlacementContract,
)
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.three_d import generate
from tests.support import template_root

pytestmark = [pytest.mark.template_checkout, pytest.mark.native_kicad, pytest.mark.slow]


def test_native_controller_shell_and_solid_fault(tmp_path: Path) -> None:
    if os.environ.get("KICAD_ASSEMBLY_NATIVE_ACCEPTANCE") != "1":
        pytest.skip("Set KICAD_ASSEMBLY_NATIVE_ACCEPTANCE=1 for pinned native acceptance")
    source = template_root()
    intent_source = source / "examples/projects/controller/docs/assembly-clearance-intent.json"
    if not intent_source.is_file():
        pytest.skip("Select the public assembly-clearance fixture checkout")

    root = tmp_path / "project"
    shutil.copytree(
        source,
        root,
        ignore=shutil.ignore_patterns(".git", "build", ".venv", "__pycache__"),
    )
    subprocess.run(("git", "-C", str(root), "init", "-q", "-b", "master"), check=True)
    island = root / "examples/projects/controller"
    intent_path = island / "docs/assembly-clearance-intent.json"
    intent = json.loads(intent_path.read_text(encoding="utf-8"))

    receipt = generate(
        root,
        "controller",
        runner="container",
        output=Path("build/assembly-clearance-native-acceptance"),
    )
    assert receipt.status == "PASS"
    assert receipt.kicad_version == "10.0.0"
    assert receipt.models is not None and receipt.models.status == "READY"
    board_receipt = Path(receipt.run_directory) / "visualization.json"
    board_sha = digest(Path(receipt.run_directory) / "board.glb")
    free_space = AssemblyFreeSpaceBox.model_validate_json(json.dumps(intent["free_space"]))
    placement = AssemblyPlacement.model_validate_json(json.dumps(intent["placement"]))
    results: dict[str, AssemblyClearanceReport] = {}

    for label, relative in intent["enclosure_models"].items():
        enclosure = island / relative
        placement_path = island / f"docs/assembly-placement-{label}.json"
        write_model(
            placement_path,
            AssemblyPlacementContract(
                project_id="controller",
                board_glb_sha256=board_sha,
                board_frame=intent["board_frame"],
                board_unit=intent["board_unit"],
                enclosure_model=enclosure.relative_to(root).as_posix(),
                enclosure_sha256=digest(enclosure),
                enclosure_frame=intent["enclosure_frame"],
                enclosure_unit=intent["enclosure_unit"],
                placement=placement,
            ),
        )
        clearance_path = island / f"docs/assembly-clearance-{label}.json"
        write_model(
            clearance_path,
            AssemblyClearanceContract(
                project_id="controller",
                placement_contract_sha256=digest(placement_path),
                free_space=free_space,
                required_margin_mm=intent["required_margin_mm"],
            ),
        )
        results[label] = build_assembly_clearance(
            root,
            "controller",
            board_receipt,
            placement_path,
            clearance_path,
            Path(f"build/assembly-clearance-native-{label}"),
        )

    clear, fault = results["clear"], results["fault"]
    assert clear.status == "CLEAR_WITHIN_BOX"
    assert clear.solid_containment_status == "BOARD_OUTSIDE_SOLID"
    assert clear.surface_status == "SEPARATED"
    assert clear.surface_gap_mm is not None and clear.surface_gap_mm > 1
    assert clear.minimum_margin_mm is not None and clear.minimum_margin_mm > 1
    assert clear.solid_enclosure_components > 0 and clear.solid_board_components > 0
    assert fault.status == "ENCLOSURE_SOLID_INTERFERENCE"
    assert fault.solid_containment_status == "BOARD_INSIDE_SOLID"
    assert fault.surface_status == "SEPARATED"
    assert fault.minimum_margin_mm is not None and fault.minimum_margin_mm > 1
    for report in (clear, fault):
        assert not report.fit_certified and not report.enclosure_mesh_clearance_assessed
        output = Path(report.output_directory)
        for name, checksum in report.artifacts_sha256.items():
            assert digest(output / name) == checksum
