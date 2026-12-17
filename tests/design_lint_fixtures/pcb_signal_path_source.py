"""Synthetic source-bound PCB signal-path receipts for regression tests."""

import json
from pathlib import Path

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    CommandEvidence,
    ComponentIdentity,
    IgnoredChecks,
    PcbConnectivitySnapshot,
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
    ValidationSummary,
)
from kicad_tooling.hwrepo.pcb_geometry_receipts import write_pcb_geometry_snapshot
from kicad_tooling.validate import hashes
from tests.design_lint_fixtures.pcb_signal_path import native_rules, pcb_snapshot

SourceBoundFixture = tuple[
    ProjectConfig,
    dict[str, str],
    Path,
    PcbConnectivitySnapshot,
    Path,
    str,
    CommandEvidence,
    Path,
    str,
]


def source_bound_fixture(root: Path) -> SourceBoundFixture:
    source_root = root / "projects/signal-path"
    source_root.mkdir(parents=True)
    project = source_root / "synthetic.kicad_pro"
    board = source_root / "synthetic.kicad_pcb"
    rules = source_root / "synthetic.kicad_dru"
    project.write_text("{}\n", encoding="utf-8")
    board.write_text("(synthetic board source)\n", encoding="utf-8")
    rules.write_text(native_rules(), encoding="utf-8")
    config = ProjectConfig(
        schema_version="1",
        kind=ProjectKind.PCB,
        assurance_profile="development",
        not_for_manufacture=True,
        project_id="synthetic-signal-path",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id="synthetic-kicad-10-0-5",
        kicad_version="10.0.5",
        image="ghcr.io/kicad/kicad:10.0.5@sha256:" + "d" * 64,
        project="projects/signal-path/synthetic.kicad_pro",
        source_roots=("projects/signal-path",),
        required_inputs=(),
        validation=PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )
    source_hashes = hashes(root, config.source_roots)

    native = root / "build/native"
    native.mkdir(parents=True)
    drc_path = native / "drc.json"
    drc_path.write_text(
        json.dumps(
            {
                "$schema": "https://schemas.kicad.org/drc.v1.json",
                "included_severities": ["error", "warning", "exclusion"],
                "kicad_version": config.kicad_version,
                "source": board.as_posix(),
                "ignored_checks": [],
                "violations": [],
                "unconnected_items": [],
                "schematic_parity": [],
            }
        ),
        encoding="utf-8",
    )
    drc_command = CommandEvidence(
        argv=(
            "kicad-cli",
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-all",
            "--exit-code-violations",
            "--schematic-parity",
            "--refill-zones",
            "--output",
            drc_path.as_posix(),
            board.as_posix(),
        ),
        started_utc="synthetic",
        returncode=0,
    )
    drc_command_path = native / "drc.command.json"
    write_model(drc_command_path, drc_command)
    summary = ValidationSummary(
        timestamp_utc="synthetic",
        checked_commit="synthetic",
        project_id=config.project_id,
        project_kind=config.kind,
        checks={
            "drc": CheckEvidence(status="PASS", returncode=0, findings=0),
            "source_scope": CheckEvidence(status="PASS", source_hashes=source_hashes),
            "source_unchanged": CheckEvidence(status="PASS", source_hashes=source_hashes),
            "toolchain": CheckEvidence(
                status="PASS", observed_version=config.kicad_version, image=config.image
            ),
        },
        status="PASS",
        artifacts_sha256={
            "drc.json": digest(drc_path),
            "drc.command.json": digest(drc_command_path),
        },
    )
    write_model(native / "summary.json", summary)

    snapshot = pcb_snapshot().model_copy(
        update={
            "board_sha256": source_hashes[board.relative_to(root).as_posix()],
            "image": config.image,
        }
    )
    snapshot_path = native / "pcb-connectivity.json"
    write_pcb_geometry_snapshot(snapshot_path, snapshot)
    pcb_command = CommandEvidence(
        argv=("python3", "native_pcb_probe.py"),
        started_utc="synthetic",
        returncode=0,
    )
    pcb_command_path = native / "pcb.command.json"
    write_model(pcb_command_path, pcb_command)
    return (
        config,
        source_hashes,
        native,
        snapshot,
        snapshot_path,
        digest(snapshot_path),
        pcb_command,
        pcb_command_path,
        digest(pcb_command_path),
    )
