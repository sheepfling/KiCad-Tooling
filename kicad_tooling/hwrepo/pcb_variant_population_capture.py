"""Capture exact-version schematic and PCB exports for named variants."""

from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path

from . import pcb_variant_native_command
from .contract_coach import pinned_image
from .contracts import (
    kicad_variant_names,
    repo_path,
    write_model,
)
from .evidence import digest
from .model_primitives import Digest, RepositoryPath
from .native_netlist_evidence import (
    capture_native_netlist_observation,
)
from .native_netlist_evidence_models import NativeNetlistObservation
from .pcb_component_inventory_models import (
    PcbVariantPopulationCoverage,
    PcbVariantPopulationEvidence,
    PcbVariantProbeReceipt,
)
from .pcb_component_population import (
    PcbVariantNetlistReceipt,
    PcbVariantPopulationSource,
    PcbVariantPositionReceipt,
)
from .pcb_variant_capture_freshness import (
    verify_variant_capture_outputs,
)
from .pcb_variant_native_command import (
    require_variant_export,
    run_variant_export,
)
from .pcb_variant_position_export import read_pcb_variant_position_export
from .pcb_variant_presence_probe import capture_variant_presence_probe
from .project_models import ProjectConfig
from .project_source_hashes import hash_project_sources as hashes
from .source_state_models import SourceHashInventory

run_variant_native_command = pcb_variant_native_command.run_variant_native_command


@dataclass(frozen=True, slots=True)
class PcbVariantPopulationCapture:
    """Variant comparison inputs and the retained source/output evidence state."""

    sources: tuple[PcbVariantPopulationSource, ...]
    coverage: PcbVariantPopulationCoverage

    def __post_init__(self) -> None:
        source_names = tuple(source.variant.casefold() for source in self.sources)
        evidence_names = tuple(item.variant.casefold() for item in self.coverage.evidence)
        if self.coverage.status == "COMPLETE":
            if len(set(source_names)) != len(source_names) or set(source_names) != set(
                evidence_names
            ):
                raise ValueError(
                    "Complete variant sources must match the source-bound evidence inventory"
                )
            evidence_by_variant = {item.variant.casefold(): item for item in self.coverage.evidence}
            for source in self.sources:
                receipt = source.position_receipt
                netlist_receipt = source.netlist_receipt
                evidence = evidence_by_variant[source.variant.casefold()]
                if (
                    receipt is None
                    or receipt.path != evidence.board_all_positions_path
                    or receipt.sha256 != evidence.board_all_positions_sha256
                ):
                    raise ValueError(
                        "Complete variant source must match its all-position export receipt"
                    )
                if (
                    netlist_receipt is None
                    or netlist_receipt.path != evidence.netlist_path
                    or netlist_receipt.sha256 != evidence.netlist_sha256
                ):
                    raise ValueError(
                        "Complete variant source must match its captured netlist receipt"
                    )
        elif self.sources:
            raise ValueError("Incomplete variant capture cannot expose parsed source records")


def supports_named_variant_pcb_values(kicad_version: str) -> bool:
    """Whether the pinned native PCB position exporter preserves variant values."""
    return kicad_version == "10.0.5"


def capture_variant_population(
    root: Path,
    config: ProjectConfig,
    output: Path,
    *,
    expected_source_hashes: SourceHashInventory,
    kicad_version: str,
) -> PcbVariantPopulationCapture:
    """Export each project-declared variant from the same pinned KiCad image."""
    root = root.resolve()
    output = output.resolve()
    try:
        relative_output = output.relative_to(root)
    except ValueError as exc:
        raise ValueError("Variant population receipts must remain inside the checkout") from exc
    if not relative_output.parts or relative_output.parts[0] != "build":
        raise ValueError("Variant population receipts must remain under ignored build/")

    base = repo_path(root, config.project)
    project = base.with_suffix(".kicad_pro")
    schematic = base.with_suffix(".kicad_sch")
    board = base.with_suffix(".kicad_pcb")
    project_relative = project.relative_to(root).as_posix()
    schematic_relative = schematic.relative_to(root).as_posix()
    board_relative = board.relative_to(root).as_posix()
    source_identity: dict[RepositoryPath, Digest] = {}
    evidence: list[PcbVariantPopulationEvidence] = []
    netlist_observations: list[NativeNetlistObservation] = []
    probe_receipt = PcbVariantProbeReceipt()

    try:
        before = hashes(root, config.source_roots)
        if before != expected_source_hashes:
            raise ValueError("Project sources changed before variant population capture")
        for relative in (project_relative, schematic_relative, board_relative):
            if relative not in before:
                raise ValueError(f"Variant population source is not declared: {relative}")
            source_identity[relative] = before[relative]
        variants = kicad_variant_names(project)
        if not variants:
            if hashes(root, config.source_roots) != before:
                raise ValueError("Project sources changed during variant population inspection")
            return PcbVariantPopulationCapture(
                sources=(),
                coverage=PcbVariantPopulationCoverage(status="NOT_APPLICABLE"),
            )

        image = pinned_image(config.image)
        output.mkdir(parents=True, exist_ok=False)
        probe_capture = capture_variant_presence_probe(
            root,
            output,
            image,
            board_path=board_relative,
            project_path=project_relative,
            source_identity=source_identity,
            variants=variants,
        )
        probe_receipt = probe_capture.receipt
        if probe_capture.issue is not None:
            raise ValueError(probe_capture.issue)
        probe_snapshot = probe_capture.snapshot
        if probe_snapshot is None:
            raise ValueError("Native PCB variant presence snapshot has no parsed response")
        sources: list[PcbVariantPopulationSource] = []
        for variant in variants:
            token = hashlib.sha256(variant.encode("utf-8")).hexdigest()[:12]
            netlist_path = output / f"variant-{token}.netlist.xml"
            all_positions_path = output / f"variant-{token}.board-all.csv"
            fitted_positions_path = output / f"variant-{token}.board-fitted.csv"
            netlist_command_path = output / f"variant-{token}.netlist.command.json"
            all_command_path = output / f"variant-{token}.board-all.command.json"
            fitted_command_path = output / f"variant-{token}.board-fitted.command.json"

            netlist_command = run_variant_export(
                root,
                output,
                image,
                (
                    "sch",
                    "export",
                    "netlist",
                    "--format",
                    "kicadxml",
                    "--variant",
                    variant,
                    "--output",
                    f"/output/{netlist_path.name}",
                    f"/work/{schematic_relative}",
                ),
            )
            write_model(netlist_command_path, netlist_command)
            require_variant_export(netlist_command, netlist_path, variant, "schematic netlist")
            netlist_observation = capture_native_netlist_observation(netlist_path)
            netlist_observations.append(netlist_observation)
            observed_netlist = netlist_observation.netlist

            all_command = run_variant_export(
                root,
                output,
                image,
                (
                    "pcb",
                    "export",
                    "pos",
                    "--format",
                    "csv",
                    "--side",
                    "both",
                    "--units",
                    "mm",
                    "--variant",
                    variant,
                    "--output",
                    f"/output/{all_positions_path.name}",
                    f"/work/{board_relative}",
                ),
            )
            write_model(all_command_path, all_command)
            require_variant_export(all_command, all_positions_path, variant, "all PCB positions")

            fitted_command = run_variant_export(
                root,
                output,
                image,
                (
                    "pcb",
                    "export",
                    "pos",
                    "--format",
                    "csv",
                    "--side",
                    "both",
                    "--units",
                    "mm",
                    "--exclude-dnp",
                    "--variant",
                    variant,
                    "--output",
                    f"/output/{fitted_positions_path.name}",
                    f"/work/{board_relative}",
                ),
            )
            write_model(fitted_command_path, fitted_command)
            require_variant_export(
                fitted_command,
                fitted_positions_path,
                variant,
                "fitted PCB positions",
            )

            all_position_export = read_pcb_variant_position_export(all_positions_path)
            fitted_position_export = read_pcb_variant_position_export(fitted_positions_path)
            board_references = all_position_export.references
            if supports_named_variant_pcb_values(kicad_version):
                if all_position_export.value_column_status != "PRESENT":
                    raise ValueError(
                        f"KiCad {kicad_version} position export has no value column for {variant!r}"
                    )
                board_values = all_position_export.values_by_reference
                board_value_status = "AVAILABLE"
            else:
                board_values = None
                board_value_status = "UNSUPPORTED_KICAD_VERSION"
            fitted_references = fitted_position_export.references
            netlist_relative = netlist_path.relative_to(root).as_posix()
            all_relative = all_positions_path.relative_to(root).as_posix()
            fitted_relative = fitted_positions_path.relative_to(root).as_posix()
            netlist_command_relative = netlist_command_path.relative_to(root).as_posix()
            all_command_relative = all_command_path.relative_to(root).as_posix()
            fitted_command_relative = fitted_command_path.relative_to(root).as_posix()
            evidence_row = PcbVariantPopulationEvidence(
                variant=variant,
                netlist_path=netlist_relative,
                netlist_sha256=netlist_observation.capture.sha256,
                netlist_command_path=netlist_command_relative,
                netlist_command_sha256=digest(netlist_command_path),
                board_all_positions_path=all_relative,
                board_all_positions_sha256=all_position_export.source_sha256,
                board_all_command_path=all_command_relative,
                board_all_command_sha256=digest(all_command_path),
                board_fitted_positions_path=fitted_relative,
                board_fitted_positions_sha256=fitted_position_export.source_sha256,
                board_fitted_command_path=fitted_command_relative,
                board_fitted_command_sha256=digest(fitted_command_path),
            )
            evidence.append(evidence_row)
            sources.append(
                PcbVariantPopulationSource(
                    variant=variant,
                    netlist=observed_netlist,
                    board_references=board_references,
                    fitted_board_references=fitted_references,
                    board_values=board_values,
                    board_value_status=board_value_status,
                    netlist_receipt=PcbVariantNetlistReceipt(
                        path=netlist_relative,
                        sha256=netlist_observation.capture.sha256,
                    ),
                    position_receipt=PcbVariantPositionReceipt(
                        path=all_relative,
                        sha256=all_position_export.source_sha256,
                    ),
                )
            )

        if hashes(root, config.source_roots) != before:
            raise ValueError("Project sources changed during variant population capture")
        verify_variant_capture_outputs(root, probe_receipt, netlist_observations, evidence)
        coverage = PcbVariantPopulationCoverage(
            status="COMPLETE",
            project_path=project_relative,
            project_sha256=source_identity[project_relative],
            schematic_path=schematic_relative,
            schematic_sha256=source_identity[schematic_relative],
            board_path=board_relative,
            board_sha256=source_identity[board_relative],
            kicad_version=kicad_version,
            image=image,
            board_variant_probe_path=(
                probe_receipt.probe.path if probe_receipt.probe is not None else None
            ),
            board_variant_probe_sha256=(
                probe_receipt.probe.sha256 if probe_receipt.probe is not None else None
            ),
            board_variant_request_path=(
                probe_receipt.request.path if probe_receipt.request is not None else None
            ),
            board_variant_request_sha256=(
                probe_receipt.request.sha256 if probe_receipt.request is not None else None
            ),
            board_variant_command_path=(
                probe_receipt.command.path if probe_receipt.command is not None else None
            ),
            board_variant_command_sha256=(
                probe_receipt.command.sha256 if probe_receipt.command is not None else None
            ),
            board_variant_presence_snapshot_path=(
                probe_receipt.snapshot.path if probe_receipt.snapshot is not None else None
            ),
            board_variant_presence_snapshot_sha256=(
                probe_receipt.snapshot.sha256 if probe_receipt.snapshot is not None else None
            ),
            evidence=tuple(evidence),
        )
        return PcbVariantPopulationCapture(tuple(sources), coverage)
    except (OSError, ValueError, TypeError, csv.Error) as exc:
        return PcbVariantPopulationCapture(
            sources=(),
            coverage=PcbVariantPopulationCoverage(
                status="BLOCKED",
                project_path=project_relative,
                project_sha256=source_identity.get(project_relative),
                schematic_path=schematic_relative,
                schematic_sha256=source_identity.get(schematic_relative),
                board_path=board_relative,
                board_sha256=source_identity.get(board_relative),
                kicad_version=kicad_version,
                image=config.image,
                board_variant_probe_path=(
                    probe_receipt.probe.path if probe_receipt.probe is not None else None
                ),
                board_variant_probe_sha256=(
                    probe_receipt.probe.sha256 if probe_receipt.probe is not None else None
                ),
                board_variant_request_path=(
                    probe_receipt.request.path if probe_receipt.request is not None else None
                ),
                board_variant_request_sha256=(
                    probe_receipt.request.sha256 if probe_receipt.request is not None else None
                ),
                board_variant_command_path=(
                    probe_receipt.command.path if probe_receipt.command is not None else None
                ),
                board_variant_command_sha256=(
                    probe_receipt.command.sha256 if probe_receipt.command is not None else None
                ),
                board_variant_presence_snapshot_path=(
                    probe_receipt.snapshot.path if probe_receipt.snapshot is not None else None
                ),
                board_variant_presence_snapshot_sha256=(
                    probe_receipt.snapshot.sha256 if probe_receipt.snapshot is not None else None
                ),
                evidence=tuple(evidence),
                issue=str(exc),
            ),
        )


def position_references(path: Path) -> tuple[str, ...]:
    """Read unique native PCB position references for review consumers."""
    return read_pcb_variant_position_export(path).references


_position_references = position_references
