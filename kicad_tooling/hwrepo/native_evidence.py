"""Re-evaluate retained native evidence against current project contracts."""

from __future__ import annotations

from pathlib import Path
from typing import TypeAlias

from kicad_tooling.hwrepo.project_models import (
    HarnessInterfaceValidationContract,
    PcbOnlyValidationContract,
    PcbValidationContract,
    ProjectKind,
    SchematicValidationContract,
    SystemWiringValidationContract,
)

from .command_evidence_models import CommandEvidence
from .contracts import read_model, repo_path
from .electrical import grounding_checks, load_analysis
from .evidence import (
    capture_source_state,
    digest,
    evidence_path,
    require_source_state_capture,
    verify_source,
)
from .native_command import svg_files
from .native_netlist_evidence import capture_native_netlist_observation
from .native_netlist_evidence_models import NativeNetlistObservation
from .native_project_validation_models import ValidationSummary
from .native_report_parsing import check_netlist_contract, check_report
from .netlist_contract_models import NetlistContract
from .product_netlist_identity import check_project_netlist_capture
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .release_contract_models import EvidenceFile
from .source_state_models import SourceState

ProjectValidation: TypeAlias = (
    PcbValidationContract
    | PcbOnlyValidationContract
    | SchematicValidationContract
    | SystemWiringValidationContract
    | HarnessInterfaceValidationContract
)


def _selected_native_configuration(
    root: Path,
    project_id: str,
    project_configuration_sources: ProjectConfigurationSources | None,
) -> tuple[ProjectConfigurationSources, bool]:
    """Reuse an injected native config or capture one for a standalone verifier."""
    injected = project_configuration_sources is not None
    if project_configuration_sources is None:
        project_configuration_sources = capture_project_configuration_by_id(root, project_id)
    elif project_configuration_sources.project.id != project_id:
        raise ValueError("Native evidence capture belongs to a different project")
    project_configuration_sources.require_current(root, label="Native evidence configuration")
    return project_configuration_sources, injected


def _require_native_configuration_identity(
    report: ValidationSummary,
    project_configuration_sources: ProjectConfigurationSources,
    *,
    required: bool,
) -> None:
    """Bind a nested native summary to the exact config supplied by its caller."""
    identity = report.project_configuration_identity
    if identity is not None and identity != project_configuration_sources.identity:
        raise ValueError("Native report used a different project configuration identity")
    if not required:
        return
    configuration_check = report.checks.get("project_configuration_sources")
    if (
        configuration_check is None
        or configuration_check.status != "PASS"
        or configuration_check.source_hashes != project_configuration_sources.source_hashes
        or (report.schema_version == "2" and identity != project_configuration_sources.identity)
    ):
        raise ValueError("Native report used a different project configuration capture")


def _native_source_capture_checks(report: ValidationSummary) -> frozenset[str]:
    if report.source_capture is None:
        return frozenset()
    return frozenset({"repository_source_capture"})


def verify_native(
    root: Path,
    reference: EvidenceFile,
    source: SourceState,
    project_id: str,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
) -> ValidationSummary:

    path = evidence_path(root, reference)
    report = read_model(path, ValidationSummary)
    verify_source(report.source, source)
    project_configuration_sources, configuration_capture_supplied = _selected_native_configuration(
        root, project_id, project_configuration_sources
    )
    project = project_configuration_sources.project
    config = project_configuration_sources.config
    validation: ProjectValidation = config.validation
    if report.checked_commit != source.commit or report.project_id != project_id:
        raise ValueError("Native report identifies a different project or source commit")
    if (
        report.project_kind != config.kind
        or report.assurance_profile != config.assurance_profile
        or report.not_for_manufacture != config.not_for_manufacture
    ):
        raise ValueError("Native report metadata differs from the project manifest")
    required = {
        "governance",
        "repository",
        "product_policy",
        "source_scope",
        "source_unchanged",
        "toolchain",
    }
    required.update(_native_source_capture_checks(report))
    if project.kind is ProjectKind.PCB:
        required.update({"erc", "schematic_svg", "drc", "netlist", "pcb_svg"})
    elif project.kind is ProjectKind.PCB_ONLY:
        required.update({"drc", "pcb_svg"})
    elif project.kind is ProjectKind.SYSTEM_WIRING:
        required.update({"erc", "schematic_svg", "system_contract"})
    elif project.kind is ProjectKind.HARNESS_INTERFACE:
        required.update({"erc", "schematic_svg", "harness_contract"})
    else:
        required.update({"erc", "schematic_svg"})
    if config.electrical is not None:
        required.add("grounding")
    if (
        config.electrical is not None
        or config.component_identity.required
        or (isinstance(validation, SchematicValidationContract) and validation.components)
    ):
        required.add("netlist")
    if (
        report.status != "PASS"
        or not required <= report.checks.keys()
        or any(
            check.status != "PASS"
            or check.error is not None
            or check.returncode not in {None, 0}
            or check.findings not in {None, 0}
            for check in report.checks.values()
        )
    ):
        raise ValueError("Native report contains failed or missing checks")
    _require_native_configuration_identity(
        report,
        project_configuration_sources,
        required=configuration_capture_supplied,
    )
    toolchain = report.checks["toolchain"]
    if toolchain.observed_version != config.kicad_version or toolchain.image != config.image:
        raise ValueError("Native toolchain differs from the pinned project toolchain")
    expected = {name: source.files_sha256[name] for name in config.required_inputs}
    if any(
        report.checks[name].source_hashes != expected
        for name in ("source_scope", "source_unchanged")
    ):
        raise ValueError("Native design inventory differs from committed inputs")
    if not report.artifacts_sha256:
        raise ValueError("Native report retains no artifacts")
    _verify_native_artifacts(path.parent, report)
    # Re-evaluate the retained native outputs, rather than trusting summary labels.

    netlist_observation: NativeNetlistObservation | None = None
    netlist: NetlistContract | None = None
    if "netlist" in required:
        expected_netlist_sha256 = report.artifacts_sha256.get("netlist.xml")
        if expected_netlist_sha256 is None:
            raise ValueError("Native netlist differs from the artifact captured by its summary")
        netlist_observation = capture_native_netlist_observation(
            path.parent / "netlist.xml",
            expected_sha256=expected_netlist_sha256,
        )
        netlist = netlist_observation.netlist

    if config.electrical is not None:
        electrical = load_analysis(root, config)
        if electrical is not None:
            if netlist is None:
                raise ValueError("Retained netlist capture is unavailable")
            # Native summaries own grounding; the full electrical contract is
            # replayed by verify_electrical through its typed evidence route.
            if any(
                row.status not in {"PASS", "NOT_APPLICABLE"}
                for row in grounding_checks(electrical.grounding, netlist)
            ):
                raise ValueError("Retained netlist fails current grounding requirements")

    commands = {"version"}
    if isinstance(validation, PcbOnlyValidationContract):
        commands.update({"drc", "pcb_svg"})
        if check_report(path.parent / "drc.json", "drc", config):
            raise ValueError("Retained DRC report contains findings")
        svg_files(path.parent, "pcb_svg")
    else:
        commands.update({"erc", "schematic_svg"})
        if check_report(path.parent / "erc.json", "erc", config):
            raise ValueError("Retained ERC report contains findings")
        svg_files(path.parent, "schematic_svg")
    if isinstance(validation, PcbValidationContract):
        commands.update({"drc", "netlist", "pcb_svg"})
        if check_report(path.parent / "drc.json", "drc", config):
            raise ValueError("Retained DRC report contains findings")
        svg_files(path.parent, "pcb_svg")
    if "netlist" in required:
        commands.add("netlist")
        if isinstance(
            validation,
            (PcbValidationContract, SchematicValidationContract),
        ):
            if netlist is None:
                raise ValueError("Retained netlist capture is unavailable")
            check_netlist_contract(netlist, validation)
        if netlist_observation is None:
            raise ValueError("Retained netlist capture is unavailable")
        check_project_netlist_capture(
            root,
            project_id,
            netlist_observation.capture,
            project_configuration_selection=ProjectConfigurationSelection.from_project(
                project_configuration_sources
            ),
        )
        if (
            config.component_identity.required
            and report.checks["netlist"].identity_status != "PASS"
        ):
            raise ValueError("Required component identity was not checked")
    for name in commands:
        filename = f"{name}.command.json"
        if filename not in report.artifacts_sha256:
            raise ValueError(f"Native command evidence is missing: {name}")
        command = read_model(path.parent / filename, CommandEvidence)
        if command.returncode != 0 or command.error is not None:
            raise ValueError(f"Retained native command failed: {name}")
    evidence_path(root, reference)
    _verify_native_artifacts(path.parent, report)
    current_source = require_source_state_capture(
        capture_source_state(root),
        purpose="Native evidence source recheck",
    )
    if current_source != source:
        raise ValueError("Repository source changed during native evidence verification")
    project_configuration_sources.require_current(root, label="Native evidence configuration")
    return report


def _verify_native_artifacts(directory: Path, report: ValidationSummary) -> None:
    for name, expected_digest in report.artifacts_sha256.items():
        if digest(repo_path(directory, name)) != expected_digest:
            raise ValueError(f"Missing or changed native artifact: {name}")
