"""Small tooling-owned checkout for source-bound CLI/MCP parity tests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import MappingProxyType

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CatalogPaths,
    CheckEvidence,
    CommandEvidence,
    ComponentIdentity,
    DesignLintPolicy,
    IgnoredChecks,
    PcbValidationContract,
    ProjectDiscovery,
    ProjectKind,
    ProjectManifest,
    ProjectTestContract,
    ToolchainRecord,
    ToolchainsCatalog,
    ValidationSummary,
)
from kicad_tooling.validate import hashes

_IMAGE = "registry.invalid/kicad:10.0.5@sha256:" + "a" * 64
PINNED_NATIVE_KICAD_IMAGES = MappingProxyType(
    {
        "10.0.0": (
            "ghcr.io/kicad/kicad:10.0.0@sha256:"
            "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3"
        ),
        "10.0.5": (
            "ghcr.io/kicad/kicad:10.0.5@sha256:"
            "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c"
        ),
    }
)
_NETLIST = (
    '<export><components><comp ref="R1"><value>1k</value>'
    "<footprint>Synthetic:R</footprint></comp></components><nets/></export>"
)


def synthetic_design_lint_project(
    base: Path,
    policy: DesignLintPolicy,
    *,
    project_id: str = "controller",
    kicad_version: str = "10.0.5",
    image: str = _IMAGE,
    custom_rules_source: str | None = None,
    project_settings_source: str | None = None,
    pcb_source: str | None = None,
    include_drc_evidence: bool = False,
) -> tuple[Path, Path]:
    """Create source-bound synthetic evidence, optionally including custom DRC rules."""
    root = base / "repository"
    catalog = root / "catalog"
    project_dir = root / "projects" / project_id
    design_dir = project_dir / "kicad"
    contract_dir = project_dir / "tests"
    native_dir = root / "build/native" / project_id
    for directory in (catalog, design_dir, contract_dir, native_dir):
        directory.mkdir(parents=True, exist_ok=True)

    source_paths = tuple(
        f"kicad/{project_id}{suffix}" for suffix in (".kicad_pro", ".kicad_sch", ".kicad_pcb")
    )
    source_bytes = {
        source_paths[0]: (
            b'{"board":{"design_settings":{"rule_severities":{}}}}\n'
            if project_settings_source is None
            else project_settings_source.encode("utf-8")
        ),
        source_paths[1]: b"synthetic schematic source\n",
        source_paths[2]: (
            b"synthetic PCB source\n" if pcb_source is None else pcb_source.encode("utf-8")
        ),
    }
    if custom_rules_source is not None:
        rules_relative = f"kicad/{project_id}.kicad_dru"
        source_paths = (*source_paths, rules_relative)
        source_bytes[rules_relative] = custom_rules_source.encode("utf-8")
    for relative, content in source_bytes.items():
        (project_dir / relative).write_bytes(content)

    write_model(
        catalog / "projects.json",
        ProjectDiscovery(
            catalogs=CatalogPaths(
                parts="catalog/parts.json",
                interfaces="catalog/interfaces.json",
                libraries="catalog/libraries.json",
                toolchains="catalog/toolchains.json",
                release_policies="catalog/release-policies.json",
            ),
            project_roots=("projects",),
        ),
    )
    write_model(
        catalog / "toolchains.json",
        ToolchainsCatalog(
            schema_version="1",
            toolchains=(
                ToolchainRecord(
                    id=f"synthetic-kicad-{kicad_version.replace('.', '-')}",
                    kicad_version=kicad_version,
                    image=image,
                    desktop_edit_policy="Synthetic parity test only",
                    installer_source="Synthetic parity test only",
                    migration_policy="Synthetic parity test only",
                ),
            ),
        ),
    )
    write_model(
        project_dir / "project.json",
        ProjectManifest(
            id=project_id,
            kind=ProjectKind.PCB,
            status="training_fixture",
            assurance_profile="training",
            toolchain_id=f"synthetic-kicad-{kicad_version.replace('.', '-')}",
            project=source_paths[0],
            source_roots=("kicad",),
            required_inputs=source_paths,
            component_identity=ComponentIdentity(required=False, part_ids=()),
        ),
    )
    write_model(
        contract_dir / "contract.json",
        ProjectTestContract(
            validation=PcbValidationContract(
                kind=ProjectKind.PCB,
                components={},
                nets={},
                expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
            ),
            design_lint=policy,
        ),
    )

    source_hashes = hashes(root, (f"projects/{project_id}/kicad",))
    netlist_path = native_dir / "netlist.xml"
    netlist_path.write_text(_NETLIST, encoding="utf-8")
    command_path = native_dir / "netlist.command.json"
    write_model(
        command_path,
        CommandEvidence(
            argv=("synthetic-kicad-cli", "export", "netlist"),
            started_utc="synthetic fixture",
            returncode=0,
        ),
    )
    artifacts_sha256 = {
        "netlist.xml": digest(netlist_path),
        "netlist.command.json": digest(command_path),
    }
    checks = {
        "source_scope": CheckEvidence(status="PASS", source_hashes=source_hashes),
        "source_unchanged": CheckEvidence(status="PASS", source_hashes=source_hashes),
        "toolchain": CheckEvidence(status="PASS", observed_version=kicad_version, image=image),
        "netlist": CheckEvidence(status="PASS", returncode=0),
    }
    if include_drc_evidence:
        board_path = project_dir / source_paths[2]
        drc_path = native_dir / "drc.json"
        drc_path.write_text(
            json.dumps(
                {
                    "$schema": "https://schemas.kicad.org/drc.v1.json",
                    "included_severities": ["error", "warning", "exclusion"],
                    "kicad_version": kicad_version,
                    "source": board_path.as_posix(),
                    "ignored_checks": [],
                    "violations": [],
                    "unconnected_items": [],
                    "schematic_parity": [],
                }
            )
            + "\n",
            encoding="utf-8",
        )
        drc_command_path = native_dir / "drc.command.json"
        write_model(
            drc_command_path,
            CommandEvidence(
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
                    board_path.as_posix(),
                ),
                started_utc="synthetic fixture",
                returncode=0,
            ),
        )
        checks["drc"] = CheckEvidence(status="PASS", returncode=0, findings=0)
        artifacts_sha256.update(
            {
                "drc.json": digest(drc_path),
                "drc.command.json": digest(drc_command_path),
            }
        )
    summary_path = native_dir / "summary.json"
    write_model(
        summary_path,
        ValidationSummary(
            timestamp_utc="synthetic fixture",
            checked_commit="LOCAL_SYNTHETIC",
            project_id=project_id,
            assurance_profile="training",
            not_for_manufacture=True,
            project_kind=ProjectKind.PCB,
            checks=checks,
            status="FAIL",
            artifacts_sha256=artifacts_sha256,
        ),
    )
    return root, summary_path


def install_synthetic_netlist(summary_path: Path, serialized_netlist: str) -> Path:
    """Write typed synthetic netlist evidence and refresh its retained digest."""
    netlist_path = summary_path.parent / "netlist.xml"
    netlist_path.write_text(serialized_netlist, encoding="utf-8")
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "netlist.xml": digest(netlist_path),
                }
            }
        ),
    )
    return netlist_path


def run_design_lint_cli(
    base: Path,
    root: Path,
    summary: Path,
    *,
    project_id: str = "controller",
    baseline_report: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run CLI inspection or reconciliation from another cwd through --root."""
    command = [
        sys.executable,
        "-I",
        "-B",
        "-m",
        "kicad_tooling.design_lint",
        "--root",
        str(root),
        "--project",
        project_id,
        "--native-summary",
        str(summary),
    ]
    if baseline_report is not None:
        command.extend(("--baseline-report", baseline_report.as_posix()))
    command.extend(("--format", "json"))
    return subprocess.run(
        tuple(command),
        cwd=base,
        env=os.environ.copy(),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
