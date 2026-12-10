"""Bind X2 Gerber geometry to current, reviewed release-export evidence."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .artifact_access import artifact_file, capture_artifact_digest, read_regular_bytes
from .contracts import repo_path
from .electrical import selected_config
from .evidence import capture_source_state, digest, require_source_state_capture
from .exports import command_arguments, verify_exports
from .model_primitives import Digest, RepositoryPath
from .pcb_gerber_x2_authorization import load_current_gerber_x2_net_tie_authorization
from .pcb_gerber_x2_excellon import read_plated_drill
from .pcb_gerber_x2_feature_geometry import (
    GerberX2CopperLayer,
    IncompleteGerberEvidence,
    read_x2_copper_layer,
)
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .project_configuration_identity_models import ProjectConfigurationIdentity
from .project_models import ProjectConfig
from .release_contract_models import EvidenceFile
from .release_report_models import ReleaseExportReport
from .report_receipt_access import read_report_receipt, selected_report_receipt_path
from .selection import resolve_project


@dataclass(frozen=True, slots=True)
class PcbGerberX2ReleaseArtifact:
    """One exact release artifact path and digest under the verified export."""

    path: Path
    sha256: Digest


@dataclass(frozen=True, slots=True)
class PcbGerberX2ReleaseCopperLayer:
    """One parsed copper layer paired with the report-declared artifact identity."""

    layer: str
    artifact: PcbGerberX2ReleaseArtifact
    geometry: GerberX2CopperLayer


@dataclass(frozen=True, slots=True)
class PcbGerberX2ReleaseInputs:
    """Current export and native evidence selected for downstream PCB analysis."""

    export_report_sha256: Digest
    source_commit: str
    project_configuration_identity: ProjectConfigurationIdentity
    board_sha256: Digest
    authorization: PcbGerberX2NetTieAuthorization
    copper_layers: tuple[PcbGerberX2ReleaseCopperLayer, ...]
    plated_drill: PcbGerberX2ReleaseArtifact
    nonplated_drill: PcbGerberX2ReleaseArtifact
    ipc_d356: PcbGerberX2ReleaseArtifact
    partial_plated_drills: tuple[PcbGerberX2ReleaseArtifact, ...] = ()


def _repo_relative(root: Path, path: Path) -> RepositoryPath:
    try:
        return path.relative_to(root).as_posix()
    except ValueError as exc:
        raise IncompleteGerberEvidence("Release artifacts must remain inside the checkout") from exc


def _artifact(
    root: Path,
    export_directory: Path,
    report: ReleaseExportReport,
    relative_path: str,
) -> PcbGerberX2ReleaseArtifact:
    report_digest = report.artifacts_sha256.get(relative_path)
    if report_digest is None:
        raise IncompleteGerberEvidence(f"Release export report does not inventory {relative_path}")
    repository_path = (export_directory.relative_to(root) / relative_path).as_posix()
    path = artifact_file(root, repository_path)
    captured = capture_artifact_digest(root, path)
    if captured.sha256 != report_digest:
        raise IncompleteGerberEvidence(
            f"Release artifact differs from its export report: {relative_path}"
        )
    return PcbGerberX2ReleaseArtifact(path=path, sha256=captured.sha256)


def _expected_file_function(index: int, count: int) -> tuple[str, str, str]:
    layer_number = index + 1
    side = "Top" if index == 0 else "Bot" if index == count - 1 else "Inr"
    return ("Copper", f"L{layer_number}", side)


def _copper_layers_match_settings(
    report: ReleaseExportReport,
    authorization: PcbGerberX2NetTieAuthorization,
) -> bool:
    selected = tuple(
        layer.casefold()
        for layer in report.settings.gerber_layers
        if layer.casefold().endswith(".cu")
    )
    expected = tuple(layer.casefold() for layer in authorization.copper_layers)
    return selected == expected


def _validate_verified_identity(
    report: ReleaseExportReport,
    authorization: PcbGerberX2NetTieAuthorization,
    config: ProjectConfig,
) -> None:
    if (
        report.status != "PASS"
        or report.source.commit is None
        or not report.source.clean
        or report.project_id != authorization.project_id
        or report.toolchain_id != authorization.toolchain_id
        or report.source.commit != authorization.source_commit
        or report.project_configuration_identity != authorization.project_configuration_identity
        or report.project_configuration_identity is None
        or config.project_id != report.project_id
        or config.toolchain_id != report.toolchain_id
        or config.kicad_version != authorization.kicad_version
        or config.image != authorization.image
        or report.commands["version"].stdout.strip() != authorization.kicad_version
        or "ipcd356" not in report.settings.supplier_formats
        or not _copper_layers_match_settings(report, authorization)
    ):
        raise IncompleteGerberEvidence(
            "Release export and current native Gerber authorization do not share one source identity"
        )


def _validate_export_commands(
    root: Path,
    export_directory: Path,
    report: ReleaseExportReport,
    config: ProjectConfig,
) -> Path:
    base = repo_path(root, config.project)
    expected_commands = command_arguments(
        report.settings,
        base,
        export_directory,
        report.assembly_variant,
    )
    for name in ("gerbers", "drill", "ipcd356"):
        observed = report.commands.get(name)
        expected = expected_commands.get(name)
        if (
            observed is None
            or expected is None
            or _normalize_export_arguments(root, observed.argv[1:])
            != _normalize_export_arguments(root, expected)
        ):
            raise IncompleteGerberEvidence(
                f"Release {name} command does not match the reviewed export settings"
            )
    if not report.settings.supplier_formats or "ipcd356" not in report.settings.supplier_formats:
        raise IncompleteGerberEvidence("IPC-D-356 continuity output is not configured")
    return base.with_suffix(".kicad_pcb")


def _normalize_export_arguments(root: Path, arguments: tuple[str, ...]) -> tuple[str, ...]:
    """Compare host and Docker command paths by their exact checkout-relative identity."""
    checkout = root.resolve()
    normalized: list[str] = []
    for argument in arguments:
        if argument.startswith("/work/"):
            relative = PurePosixPath(argument).relative_to("/work")
            if ".." in relative.parts:
                normalized.append(f"<invalid-container-path>/{relative.as_posix()}")
            else:
                normalized.append(f"<checkout>/{relative.as_posix()}")
            continue
        path = Path(argument)
        if path.is_absolute():
            try:
                relative_path = path.relative_to(checkout)
            except ValueError:
                normalized.append(argument)
            else:
                if ".." in relative_path.parts:
                    normalized.append(f"<invalid-checkout-path>/{relative_path.as_posix()}")
                else:
                    normalized.append(f"<checkout>/{relative_path.as_posix()}")
            continue
        normalized.append(argument)
    return tuple(normalized)


def _drill_function(
    root: Path,
    export_directory: Path,
    report: ReleaseExportReport,
    relative_path: str,
    expected_function: str,
) -> PcbGerberX2ReleaseArtifact:
    artifact = _artifact(root, export_directory, report, relative_path)
    try:
        content = read_regular_bytes(artifact.path, maximum=128 * 1024 * 1024).content
        header = content[: min(len(content), 64 * 1024)].decode("ascii")
    except (OSError, UnicodeError, ValueError) as exc:
        raise IncompleteGerberEvidence(
            "Release Excellon evidence is not a bounded regular file"
        ) from exc
    expected_header = f"; #@! TF.FileFunction,{expected_function}"
    if expected_header not in header.splitlines():
        raise IncompleteGerberEvidence(
            f"Release Excellon file function does not identify {expected_function} drills"
        )
    if digest(artifact.path) != artifact.sha256:
        raise IncompleteGerberEvidence("Release Excellon file changed during capture")
    return artifact


def _bind_verified_report(
    root: Path,
    export_directory: Path,
    report: ReleaseExportReport,
    report_sha256: Digest,
    authorization: PcbGerberX2NetTieAuthorization,
    config: ProjectConfig,
) -> PcbGerberX2ReleaseInputs:
    """Bind geometry only after the public export verifier accepted its receipt."""
    _validate_verified_identity(report, authorization, config)
    board = _validate_export_commands(root, export_directory, report, config)
    try:
        current_board_sha256 = digest(board)
    except (OSError, ValueError) as exc:
        raise IncompleteGerberEvidence("Current native PCB source is unavailable") from exc
    if current_board_sha256 != authorization.board_sha256:
        raise IncompleteGerberEvidence(
            "Native PCB source hash differs from the current net-tie authorization"
        )
    board_stem = board.stem
    layers: list[PcbGerberX2ReleaseCopperLayer] = []
    for index, layer in enumerate(authorization.copper_layers):
        relative = f"fabrication/{board_stem}-{layer.replace('.', '_')}.gbr"
        artifact = _artifact(root, export_directory, report, relative)
        geometry = read_x2_copper_layer(
            artifact.path,
            _expected_file_function(index, len(authorization.copper_layers)),
        )
        if geometry.source_sha256 != artifact.sha256 or digest(artifact.path) != artifact.sha256:
            raise IncompleteGerberEvidence(
                f"Copper Gerber changed while its geometry was captured: {relative}"
            )
        layers.append(
            PcbGerberX2ReleaseCopperLayer(layer=layer, artifact=artifact, geometry=geometry)
        )

    plated_name = f"fabrication/{board_stem}-PTH.drl"
    nonplated_name = f"fabrication/{board_stem}-NPTH.drl"
    copper_layer_count = len(authorization.copper_layers)
    plated = _drill_function(
        root,
        export_directory,
        report,
        plated_name,
        f"Plated,1,{copper_layer_count},PTH",
    )
    nonplated = _drill_function(
        root,
        export_directory,
        report,
        nonplated_name,
        f"NonPlated,1,{copper_layer_count},NPTH",
    )
    partial_drills: list[PcbGerberX2ReleaseArtifact] = []
    standard_drills = {plated_name, nonplated_name}
    partial_names = tuple(
        sorted(
            (
                name
                for name in report.artifacts_sha256
                if name.startswith(f"fabrication/{board_stem}-")
                and name.endswith(".drl")
                and name not in standard_drills
            ),
            key=str.casefold,
        )
    )
    for relative in partial_names:
        artifact = _artifact(root, export_directory, report, relative)
        drill_evidence = read_plated_drill(artifact.path, copper_layer_count)
        if drill_evidence.source_sha256 != artifact.sha256:
            raise IncompleteGerberEvidence(
                f"Partial-stack Excellon changed while its span was captured: {relative}"
            )
        partial_drills.append(artifact)
    ipc_d356 = _artifact(root, export_directory, report, "fabrication/board.d356")
    if digest(ipc_d356.path) != ipc_d356.sha256:
        raise IncompleteGerberEvidence("IPC-D-356 file changed during capture")
    if digest(board) != authorization.board_sha256:
        raise IncompleteGerberEvidence("Native PCB source changed during Gerber capture")
    return PcbGerberX2ReleaseInputs(
        export_report_sha256=report_sha256,
        source_commit=authorization.source_commit,
        project_configuration_identity=authorization.project_configuration_identity,
        board_sha256=authorization.board_sha256,
        authorization=authorization,
        copper_layers=tuple(layers),
        plated_drill=plated,
        nonplated_drill=nonplated,
        ipc_d356=ipc_d356,
        partial_plated_drills=tuple(partial_drills),
    )


def capture_current_pcb_gerber_x2_release_inputs(
    root: Path,
    export_receipt: Path,
    electrical_receipt: Path,
) -> PcbGerberX2ReleaseInputs:
    """Verify current release evidence, then bind its exact Gerber and drill bytes."""
    root = root.resolve()
    receipt_path = selected_report_receipt_path(root, export_receipt, "exports.json")
    loaded = read_report_receipt(receipt_path, ReleaseExportReport)
    report = loaded.report
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Current project source could not be verified for Gerber export review",
    )
    project = resolve_project(root, report.project_id)
    reference = EvidenceFile(
        path=_repo_relative(root, receipt_path),
        sha256=loaded.sha256,
    )
    verified = verify_exports(
        root,
        reference,
        source,
        report.project_id,
        project.config,
    )
    if verified != report or digest(receipt_path) != loaded.sha256:
        raise IncompleteGerberEvidence("Release export receipt changed during verification")
    authorization = load_current_gerber_x2_net_tie_authorization(root, electrical_receipt)
    config = selected_config(root, report.project_id)
    result = _bind_verified_report(
        root,
        receipt_path.parent,
        verified,
        loaded.sha256,
        authorization,
        config,
    )
    current_source = require_source_state_capture(
        capture_source_state(root),
        purpose="Project source could not be reverified after Gerber capture",
    )
    if current_source != source or digest(receipt_path) != loaded.sha256:
        raise IncompleteGerberEvidence("Project source or export report changed during capture")
    return result
