"""Build a source-bound searchable atlas of exact native netlist membership."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .connectivity_atlas_html import render_connectivity_atlas
from .connectivity_atlas_models import (
    ConnectivityAtlasComponent,
    ConnectivityAtlasPin,
    ConnectivityAtlasReport,
)
from .contracts import write_model
from .evidence import digest
from .native_netlist_evidence import (
    native_netlist_evidence_matches,
    read_bound_native_netlist,
)
from .native_netlist_evidence_models import BoundNativeNetlistEvidence
from .netlist_contract_models import NetlistContract
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_source_hashes import hash_project_sources
from .release_contract_models import EvidenceFile
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import freeze_path_digest_inventory

MAX_ATLAS_COMPONENTS = 10_000
MAX_ATLAS_PINS = 20_000


@dataclass(frozen=True, slots=True)
class ConnectivityAtlasFreshnessEvidence:
    """Captured project and native inputs that authorize atlas publication."""

    root: Path
    configuration_sources: ProjectConfigurationSources
    native_summary_path: Path
    native_evidence: BoundNativeNetlistEvidence

    def verify(self) -> None:
        """Reject source or retained-netlist changes before publishing the atlas."""
        self.configuration_sources.require_current(
            self.root, label="Connectivity-atlas project configuration"
        )
        config = self.configuration_sources.config
        if hash_project_sources(
            self.root, config.source_roots
        ) != self.native_evidence.source_hashes or not (
            native_netlist_evidence_matches(self.native_summary_path, self.native_evidence.identity)
        ):
            raise ValueError(
                "Project source or selected native netlist evidence changed during atlas export"
            )


def _selected_summary(root: Path, value: Path) -> tuple[Path, EvidenceFile]:
    candidate = value.expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    if candidate.is_dir():
        candidate = candidate / "summary.json"
    summary_path = candidate.resolve(strict=True)
    try:
        relative = summary_path.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError("Native summary must be inside the selected project checkout") from exc
    if not summary_path.is_file():
        raise ValueError("Native summary must be a regular file")
    return summary_path, EvidenceFile(path=relative, sha256=digest(summary_path))


def _atlas_records(
    observed: NetlistContract,
) -> tuple[tuple[ConnectivityAtlasComponent, ...], tuple[ConnectivityAtlasPin, ...]]:
    components_by_reference = observed.components
    symbols = observed.component_symbols
    dnp = {item.casefold() for item in observed.dnp_components}
    components = tuple(
        ConnectivityAtlasComponent(
            reference=reference,
            value=record.value,
            symbol=symbols.get(reference),
            footprint=record.footprint or None,
            part_id=record.part_id,
            dnp=reference.casefold() in dnp,
        )
        for reference, record in sorted(
            components_by_reference.items(), key=lambda item: item[0].casefold()
        )
    )
    if len(components) > MAX_ATLAS_COMPONENTS:
        raise ValueError("Native netlist has too many components for the bounded atlas")
    component_keys = {item.reference.casefold() for item in components}
    pins: list[ConnectivityAtlasPin] = []

    def append_pin(
        pin: str,
        *,
        net: str | None,
        group: str | None,
        state: Literal["CONNECTED", "UNCONNECTED"],
    ) -> None:
        reference, separator, _number = pin.rpartition(".")
        if not separator or reference.casefold() not in component_keys:
            raise ValueError(f"Native pin has no matching component record: {pin}")
        pins.append(
            ConnectivityAtlasPin(
                pin=pin,
                reference=reference,
                net=net,
                unconnected_group=group,
                state=state,
                function=observed.pin_functions.get(pin),
                electrical_type=observed.pin_electrical_types.get(pin),
            )
        )
        if len(pins) > MAX_ATLAS_PINS:
            raise ValueError("Native netlist has too many pins for the bounded atlas")

    for net, members in sorted(observed.nets.items()):
        for pin in sorted(members):
            append_pin(pin, net=net, group=None, state="CONNECTED")
    for group, members in sorted(observed.unconnected_nets.items()):
        for pin in sorted(members):
            append_pin(pin, net=None, group=group, state="UNCONNECTED")
    return components, tuple(pins)


def build_connectivity_atlas(
    root: Path,
    project_id: str,
    native_summary: Path,
    output: Path | None = None,
) -> ConnectivityAtlasReport:
    """Render current native pin membership without inferring paths between nets."""
    root = root.resolve()
    configuration_sources = capture_project_configuration_by_id(root, project_id)
    config = configuration_sources.config
    summary_path, reference = _selected_summary(root, native_summary)
    evidence = read_bound_native_netlist(root, reference, configuration_sources)
    observed = evidence.observed
    identity = evidence.identity
    summary = evidence.summary
    source_hashes = evidence.source_hashes
    if summary.project_id != project_id:
        raise ValueError("Native summary belongs to a different project")
    netlist_check = summary.checks["netlist"]
    toolchain = summary.checks["toolchain"]
    if toolchain.observed_version is None:
        raise ValueError("Native summary does not retain the observed KiCad version")
    components, pins = _atlas_records(observed)
    if not pins:
        raise ValueError("Native netlist contains no connected or unconnected pin records")
    freshness = ConnectivityAtlasFreshnessEvidence(
        root=root,
        configuration_sources=configuration_sources,
        native_summary_path=summary_path,
        native_evidence=evidence,
    )
    with staged_source_bound_receipt(
        freshness,
        project_id,
        output or Path("build/connectivity-atlas") / f"{project_id}-{uuid4().hex[:12]}",
    ) as publication:
        report = ConnectivityAtlasReport(
            project_id=project_id,
            source_commit=summary.checked_commit,
            toolchain_id=config.toolchain_id,
            kicad_version=toolchain.observed_version,
            native_summary=reference.path,
            native_summary_sha256=identity.summary_sha256,
            netlist_sha256=identity.netlist_sha256,
            netlist_command_sha256=identity.command_sha256,
            native_summary_status=summary.status,
            native_netlist_check_status=netlist_check.status,
            native_netlist_findings=netlist_check.findings,
            native_netlist_error=netlist_check.error,
            source_hashes=source_hashes,
            components=components,
            pins=pins,
            output_directory=str(publication.output_directory),
        )
        html_path = publication.staging_directory / "index.html"
        html_path.write_text(render_connectivity_atlas(root, report), encoding="utf-8")
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory({"index.html": digest(html_path)})
            }
        )
        write_model(publication.staging_directory / "connectivity-atlas.json", report)
    return report
