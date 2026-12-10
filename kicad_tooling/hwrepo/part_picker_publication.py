"""Capture and atomically publish one source-bound parts-picker receipt."""

from __future__ import annotations

import stat
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .command_evidence_models import CommandEvidence
from .contract_coach import NetlistRunner, receipt_directory_path
from .contracts import model_json_bytes, read_model
from .evidence import digest
from .model_primitives import RepositoryPath
from .native_netlist_evidence import (
    capture_native_netlist_evidence,
    native_netlist_evidence_matches,
)
from .native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from .part_cad import read_cad_components
from .part_picker import component_inventories_match, create_picker, picker_choices
from .part_picker_view import picker_text, render_picker, save_picker
from .part_selection_models import PartPickerReport
from .part_selection_sources import (
    PartCadSourceSnapshot,
    capture_part_cad_source_snapshot,
    read_parts_catalog,
    require_part_cad_source_snapshot_current,
)
from .project_configuration_sources import ProjectConfigurationSources
from .purchasing import read_components
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import Digest, PathDigestInventory, freeze_path_digest_inventory


class _PickerInputsChanged(ValueError):
    """The candidate was valid when prepared but is stale at publication time."""


def _empty_artifact_inventory() -> PathDigestInventory:
    return freeze_path_digest_inventory({})


def _summary_path(root: Path, native_summary: Path | None) -> Path | None:
    if native_summary is None:
        return None
    requested = native_summary if native_summary.is_absolute() else root / native_summary
    return requested / "summary.json" if requested.is_dir() else requested


def _configuration(snapshot: PartCadSourceSnapshot) -> ProjectConfigurationSources:
    configuration = snapshot.project_configuration_sources
    if configuration is None:
        raise ValueError("Parts-picker source snapshot has no captured project configuration")
    return configuration


def _captured_assets(
    publication: StagedReceiptDirectory,
    report: PartPickerReport,
) -> PathDigestInventory:
    """Bind the native capture files created by the candidate service."""
    stage = publication.staging_directory
    commands: Mapping[str, CommandEvidence] = (
        {} if report.evidence is None else report.evidence.commands
    )
    allowed = {f"{name}.command.json" for name in commands} | {"netlist.xml"}
    if report.selection_template is not None:
        allowed.add("selection-draft.json")
    assets: dict[RepositoryPath, Digest] = {}
    for path in stage.iterdir():
        if path.name not in allowed or not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError(f"Unexpected parts-picker capture artifact: {path.name}")
        assets[path.name] = digest(path)
    if report.status != "BLOCKED":
        if report.selection_template is None or "selection-draft.json" not in assets:
            raise ValueError("A ready picker must retain its empty selection draft")
        if "netlist.xml" not in assets:
            raise ValueError("A ready picker must retain its native netlist")
        if report.evidence is None or set(commands) != {
            path.removesuffix(".command.json") for path in assets if path.endswith(".command.json")
        }:
            raise ValueError("Picker command evidence differs from retained command artifacts")
    for name, command in commands.items():
        artifact = stage / f"{name}.command.json"
        if artifact.exists() and read_model(artifact, CommandEvidence) != command:
            raise ValueError(f"Picker command artifact differs from its captured report: {name}")
    return freeze_path_digest_inventory(assets)


@dataclass(slots=True)
class PartPickerFreshnessEvidence:
    """Revalidate the picker projection and its complete staged receipt."""

    root: Path
    project_id: str
    snapshot: PartCadSourceSnapshot
    native_summary: Path | None
    native_identity: NativeNetlistEvidenceIdentity | None
    publication: StagedReceiptDirectory
    report: PartPickerReport | None = None
    captured_assets: PathDigestInventory = field(default_factory=_empty_artifact_inventory)

    @property
    def staging_directory(self) -> Path:
        return self.publication.staging_directory

    @property
    def output_directory(self) -> Path:
        return self.publication.output_directory

    def bind(self, report: PartPickerReport) -> PartPickerReport:
        """Rebind temporary paths, retain capture artifacts, then render the report."""
        evidence = report.evidence
        if evidence is not None:
            evidence = evidence.model_copy(update={"receipt_dir": str(self.output_directory)})
        report = report.model_copy(
            update={"receipt_dir": str(self.output_directory), "evidence": evidence}
        )
        if report.status == "BLOCKED":
            (self.staging_directory / "selection-draft.json").unlink(missing_ok=True)
        self.captured_assets = _captured_assets(self.publication, report)
        self.report = report
        save_picker(self.staging_directory, report)
        return report

    def verify(self) -> None:
        """Publish a current projection or downgrade it to a coherent blocked receipt."""
        report = self.report
        if report is None:
            raise ValueError("Parts-picker report was not bound before publication")
        self._verify_receipt(report)
        if report.status == "BLOCKED":
            return
        try:
            self._verify_projection(report)
        except _PickerInputsChanged as error:
            self._publish_blocked_projection(report, str(error))

    def _verify_projection(self, report: PartPickerReport) -> None:
        try:
            require_part_cad_source_snapshot_current(self.root, self.project_id, self.snapshot)
        except (OSError, ValueError, TypeError) as error:
            raise _PickerInputsChanged(str(error)) from error

        evidence = report.evidence
        if evidence is None or evidence.status != "READY_FOR_REVIEW":
            raise _PickerInputsChanged("Native netlist evidence is no longer reviewable")
        netlist = self.staging_directory / "netlist.xml"
        if not netlist.is_file() or digest(netlist) != evidence.netlist_sha256:
            raise _PickerInputsChanged("Retained picker netlist changed before publication")
        if self.native_summary is not None and not native_netlist_evidence_matches(
            self.native_summary, self.native_identity
        ):
            raise _PickerInputsChanged(
                "Saved native summary, netlist, or command evidence changed before publication"
            )
        if self.native_summary is not None and (
            self.native_identity is None or digest(netlist) != self.native_identity.netlist_sha256
        ):
            raise _PickerInputsChanged("Retained picker netlist differs from its saved summary")

        try:
            configuration = _configuration(self.snapshot)
            components = read_cad_components(
                self.root,
                self.project_id,
                project_configuration_sources=configuration,
            )
            native = read_components(netlist)
            if not component_inventories_match(components, native):
                raise ValueError("Native and editable component inventories no longer match")
            items, choices = picker_choices(
                self.root,
                self.project_id,
                components,
                read_parts_catalog(self.root, configuration),
                configuration,
            )
        except (OSError, ValueError, TypeError) as error:
            raise _PickerInputsChanged(str(error)) from error
        if report.items != items or report.choices != choices:
            raise _PickerInputsChanged("Parts-picker choices no longer match current source inputs")
        expected_status = "READY" if choices else "NEEDS_CATALOG"
        if report.status != expected_status:
            raise _PickerInputsChanged("Parts-picker status no longer matches its catalog choices")
        template = report.selection_template
        if (
            template is None
            or template.project_id != self.project_id
            or template.preconditions != self.snapshot.preconditions
            or template.assignments
            or template.locked
        ):
            raise _PickerInputsChanged("Parts-picker selection template changed before publication")

    def _publish_blocked_projection(self, report: PartPickerReport, reason: str) -> None:
        """Keep the captured diagnostics but remove every stale interactive choice."""
        (self.staging_directory / "selection-draft.json").unlink(missing_ok=True)
        self.captured_assets = freeze_path_digest_inventory(
            {
                name: digest(self.staging_directory / name)
                for name in self.captured_assets
                if name != "selection-draft.json"
            }
        )
        blocked = PartPickerReport(
            status="BLOCKED",
            project_id=report.project_id,
            receipt_dir=str(self.output_directory),
            evidence=report.evidence,
            issues=(
                *report.issues,
                (
                    "Picker inputs changed before publication; no choices were published. "
                    f"Create a fresh picker. {reason}"
                ),
            ),
        )
        self.report = blocked
        save_picker(self.staging_directory, blocked)
        self._verify_receipt(blocked)

    def _verify_receipt(self, report: PartPickerReport) -> None:
        stage = self.staging_directory
        expected = set(self.captured_assets) | {"report.json", "report.txt", "index.html"}
        if report.status == "BLOCKED":
            if report.selection_template is not None:
                raise ValueError("Blocked parts-picker receipt cannot contain a selection template")
            expected.discard("selection-draft.json")
        else:
            expected.add("selection-draft.json")
        actual: set[str] = set()
        for path in stage.iterdir():
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError(f"Unexpected non-file in parts-picker stage: {path.name}")
            actual.add(path.name)
        if actual != expected:
            raise ValueError("Staged parts-picker artifact inventory changed before publication")
        for name, expected_digest in self.captured_assets.items():
            if digest(stage / name) != expected_digest:
                raise ValueError(f"Staged native picker artifact changed: {name}")
        if report.status != "BLOCKED":
            template = report.selection_template
            assert template is not None
            draft = (template.model_dump_json(indent=2) + "\n").encode("utf-8")
            if (stage / "selection-draft.json").read_bytes() != draft:
                raise ValueError("Staged selection draft differs from its typed report")
        if (stage / "report.json").read_bytes() != model_json_bytes(report):
            raise ValueError("Staged parts-picker JSON differs from its typed report")
        if (stage / "report.txt").read_text(encoding="utf-8") != picker_text(report) + "\n":
            raise ValueError("Staged parts-picker text differs from its typed report")
        if (stage / "index.html").read_text(encoding="utf-8") != render_picker(report):
            raise ValueError("Staged parts-picker page differs from its typed report")


def prepare_picker_receipt(
    root: Path,
    project_id: str,
    output: Path,
    runner: NetlistRunner,
    native_summary: Path | None = None,
) -> PartPickerReport:
    """Prepare and atomically publish one complete picker receipt for all surfaces."""
    root = root.resolve()
    output = receipt_directory_path(root, output)
    summary = _summary_path(root, native_summary)

    def capture(publication: StagedReceiptDirectory) -> PartPickerFreshnessEvidence:
        snapshot = capture_part_cad_source_snapshot(root, project_id)
        identity = None
        if summary is not None:
            try:
                identity = capture_native_netlist_evidence(summary)
            except (OSError, ValueError):
                pass
        return PartPickerFreshnessEvidence(
            root=root,
            project_id=project_id,
            snapshot=snapshot,
            native_summary=summary,
            native_identity=identity,
            publication=publication,
        )

    with staged_source_bound_receipt_from_factory(
        root,
        project_id,
        output,
        capture,
    ) as (publication, freshness):
        report = create_picker(
            root,
            project_id,
            publication.staging_directory,
            runner,
            native_summary,
            source_snapshot=freshness.snapshot,
        )
        freshness.bind(report)
    if freshness.report is None:
        raise RuntimeError("Parts-picker publication completed without a report")
    return freshness.report
