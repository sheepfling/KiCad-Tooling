"""Synthetic board-only project and native DRC receipt for lint tests."""

import json
from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    IgnoredChecks,
    PcbOnlyValidationContract,
    ProjectKind,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.pcb_clearance_minimum_models import PcbClearanceMinimumMap
from tests.synthetic_design_lint_project import synthetic_design_lint_project


def board_only_project(tmp_path: Path) -> tuple[Path, Path]:
    policy = DesignLintPolicy(
        pcb_clearance_minimum_map=PcbClearanceMinimumMap(
            basis="Synthetic fabrication requirement", minimum_clearance_nm=200_000
        )
    )
    root, summary_path = synthetic_design_lint_project(
        tmp_path,
        policy,
        include_drc_evidence=True,
        project_settings_source='{"board":{"design_settings":{"rules":{"min_clearance":0.1}}}}',
    )
    project = root / "projects/controller"
    manifest_path = project / "project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(manifest_path, manifest.model_copy(update={"kind": ProjectKind.PCB_ONLY}))
    contract_path = project / "tests/contract.json"
    write_model(
        contract_path,
        ProjectTestContract(
            validation=PcbOnlyValidationContract(
                kind=ProjectKind.PCB_ONLY, expected_ignored_checks=IgnoredChecks(erc=(), drc=())
            ),
            design_lint=policy,
        ),
    )
    summary = read_model(summary_path, ValidationSummary)
    checks = {key: value for key, value in summary.checks.items() if key != "netlist"}
    command_path = summary_path.parent / "drc.command.json"
    command = json.loads(command_path.read_text())
    command["argv"].remove("--schematic-parity")
    command_path.write_text(json.dumps(command))
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "project_kind": ProjectKind.PCB_ONLY,
                "checks": checks,
                "artifacts_sha256": {
                    "drc.json": digest(summary_path.parent / "drc.json"),
                    "drc.command.json": digest(command_path),
                },
            }
        ),
    )
    (summary_path.parent / "netlist.xml").unlink()
    (summary_path.parent / "netlist.command.json").unlink()
    return root, summary_path
