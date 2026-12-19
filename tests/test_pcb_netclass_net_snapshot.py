"""Require complete, matching native evidence for net-class absence reviews."""

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_netclass_net_review import netclass_net_candidates
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def test_partial_or_mismatched_snapshot_cannot_establish_absence(tmp_path: Path) -> None:
    project = tmp_path / "board.kicad_pro"
    project.write_text(
        '{"net_settings":{"netclass_assignments":{"OLD":["Default"]}}}', encoding="utf-8"
    )
    hashes = {project.name: digest(project)}
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            kind=ProjectKind.PCB,
            project=project.name,
            project_id="test",
            kicad_version="10.0.5",
            image="synthetic",
        ),
    )
    observed = NetlistContract.model_validate_json(
        '{"components":{"R1":{"value":"1k","footprint":"Synthetic:R"}},"nets":{"DATA":["R1.1"]}}'
    )
    partial = capture_connectivity_snapshot(
        "test", observed, hashes, "a" * 64, "10.0.5", "synthetic"
    )
    assert partial.coverage == "PARTIAL"
    assert not netclass_net_candidates(tmp_path, config, hashes, observed, partial)


def test_complete_snapshot_with_different_source_is_rejected(tmp_path: Path) -> None:
    project = tmp_path / "board.kicad_pro"
    project.write_text(
        '{"net_settings":{"netclass_assignments":{"OLD":["Default"]}}}', encoding="utf-8"
    )
    hashes = {project.name: digest(project)}
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            kind=ProjectKind.PCB,
            project=project.name,
            project_id="test",
            kicad_version="10.0.5",
            image="synthetic",
        ),
    )
    observed = NetlistContract.model_validate_json(
        '{"components":{"R1":{"value":"1k","footprint":"Synthetic:R"}},'
        '"component_symbols":{"R1":"Synthetic:R"},"component_pin_numbers":{"R1":["1"]},'
        '"complete_symbol_inventories":["R1"],"nets":{"DATA":["R1.1"]}}'
    )
    complete = capture_connectivity_snapshot(
        "test", observed, hashes, "a" * 64, "10.0.5", "synthetic"
    )
    assert complete.coverage == "COMPLETE"
    assert len(netclass_net_candidates(tmp_path, config, hashes, observed, complete)) == 1
    mismatched = complete.model_copy(update={"source_hashes": {project.name: "b" * 64}})
    assert not netclass_net_candidates(tmp_path, config, hashes, observed, mismatched)
    wrong_toolchain = complete.model_copy(update={"toolchain_image": "other"})
    assert not netclass_net_candidates(tmp_path, config, hashes, observed, wrong_toolchain)


def test_changed_netlist_cannot_reuse_complete_snapshot(tmp_path: Path) -> None:
    project = tmp_path / "board.kicad_pro"
    project.write_text(
        '{"net_settings":{"netclass_assignments":{"OLD":["Default"]}}}', encoding="utf-8"
    )
    hashes = {project.name: digest(project)}
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            kind=ProjectKind.PCB,
            project=project.name,
            project_id="test",
            kicad_version="10.0.5",
            image="synthetic",
        ),
    )
    original = NetlistContract.model_validate_json(
        '{"components":{"R1":{"value":"1k","footprint":"Synthetic:R"}},'
        '"component_symbols":{"R1":"Synthetic:R"},"component_pin_numbers":{"R1":["1"]},'
        '"complete_symbol_inventories":["R1"],"nets":{"OLD":["R1.1"]}}'
    )
    snapshot = capture_connectivity_snapshot(
        "test", original, hashes, "a" * 64, "10.0.5", "synthetic"
    )
    changed = original.model_copy(update={"nets": {"DATA": ("R1.1",)}})
    with pytest.raises(ValueError, match="differs from its native snapshot"):
        netclass_net_candidates(tmp_path, config, hashes, changed, snapshot)
