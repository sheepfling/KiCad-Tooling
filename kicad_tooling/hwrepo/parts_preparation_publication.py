"""Stage and revalidate one source-bound purchasing review receipt."""

from __future__ import annotations

import re
import stat
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .command_evidence_models import CommandEvidence
from .contract_coach import NetlistRunner
from .contracts import read_model
from .electrical_project_context import resolve_electrical_project_context
from .evidence import digest
from .model_primitives import RepositoryPath
from .native_netlist_evidence import (
    capture_native_netlist_evidence,
    native_netlist_evidence_matches,
)
from .native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from .parts_operation_models import PartsPreparationRequest
from .parts_receipts import PartsOutputManifest
from .parts_view import render_html
from .purchasing_models import PurchasingReport
from .purchasing_review_csv import PurchasingCsvArtifactName, review_csv_contents
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import (
    Digest,
    PathDigestInventory,
    SourceHashInventory,
    freeze_path_digest_inventory,
)

_COMMAND_NAME = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
_REPORT_FILES = frozenset({"report.json", "report.txt", "index.html", "parts-artifacts.json"})
_PURCHASING_FILES = frozenset({"bom.csv", "digikey.csv"})


@dataclass(frozen=True, slots=True)
class PartsPreparationOperations:
    """Typed workflow dependencies used by staged order-review publication."""

    planned_receipt: Callable[[Path, str, Path | None], Path]
    input_hashes: Callable[[Path, str, Path | None], PathDigestInventory]
    prepare: Callable[
        [
            Path,
            str,
            Path,
            NetlistRunner,
            Path | None,
            Path | None,
            int | None,
            int | None,
            int | None,
        ],
        PurchasingReport,
    ]
    save_report: Callable[[Path, PurchasingReport], None]
    text_report: Callable[[PurchasingReport], str]


class _PartsInputsChanged(ValueError):
    """The report projection or one of its captured inputs became stale."""


def _empty_digests() -> PathDigestInventory:
    return freeze_path_digest_inventory({})


def _native_summary_path(root: Path, request: PartsPreparationRequest) -> Path | None:
    selected = request.native_summary
    if selected is None:
        return None
    return (selected if selected.is_absolute() else root / selected).resolve()


@dataclass(slots=True)
class PartsPreparationFreshnessEvidence:
    """Bind the order plan, native evidence and exact staged receipt inventory."""

    root: Path
    request: PartsPreparationRequest
    publication: StagedReceiptDirectory
    operations: PartsPreparationOperations
    source_hashes: SourceHashInventory | None = None
    input_hashes: PathDigestInventory | None = None
    native_identity: NativeNetlistEvidenceIdentity | None = None
    capture_error: str | None = None
    captured_assets: PathDigestInventory = field(default_factory=_empty_digests)
    report: PurchasingReport | None = None

    @classmethod
    def capture(
        cls,
        root: Path,
        request: PartsPreparationRequest,
        publication: StagedReceiptDirectory,
        operations: PartsPreparationOperations,
    ) -> PartsPreparationFreshnessEvidence:
        """Freeze project, policy and selected-summary identity before planning."""
        result = cls(root, request, publication, operations)
        try:
            result.source_hashes = resolve_electrical_project_context(
                root, request.project_id
            ).source_hashes
            result.input_hashes = operations.input_hashes(
                root, request.project_id, request.requested_preferences
            )
            selected_summary = _native_summary_path(root, request)
            if selected_summary is not None:
                result.native_identity = capture_native_netlist_evidence(selected_summary)
        except (OSError, ValueError, TypeError, KeyError) as error:
            result.capture_error = str(error)
        return result

    def bind(self, report: PurchasingReport) -> PurchasingReport:
        """Rebind public paths and serialize the report into the private stage."""
        evidence = report.evidence
        if evidence is not None:
            evidence = evidence.model_copy(
                update={"receipt_dir": str(self.publication.output_directory)}
            )
        report = report.model_copy(
            update={
                "receipt_dir": str(self.publication.output_directory),
                "evidence": evidence,
            }
        )
        if report.status == "BLOCKED":
            self._remove_order_files()
            report = report.model_copy(update={"plan": None, "artifacts": ()})
        self.captured_assets = self._capture_assets(report)
        self.report = report
        self.operations.save_report(self.publication.staging_directory, report)
        return report

    def verify(self) -> None:
        """Publish stable plans, or turn late source drift into a blocked receipt."""
        report = self.report
        if report is None:
            raise ValueError("Purchasing report was not bound before publication")
        self._verify_serialization(report)
        if report.status != "BLOCKED":
            try:
                self._verify_projection(report)
            except _PartsInputsChanged as error:
                report = self._blocked(report, str(error))
                self.report = report
                self.operations.save_report(self.publication.staging_directory, report)
                self._verify_serialization(report)

    def _capture_assets(self, report: PurchasingReport) -> PathDigestInventory:
        stage = self.publication.staging_directory
        commands: Mapping[str, CommandEvidence] = (
            {} if report.evidence is None else report.evidence.commands
        )
        command_files: set[str] = set()
        for name in commands:
            if _COMMAND_NAME.fullmatch(name) is None:
                raise ValueError(f"Unexpected native command evidence name: {name!r}")
            command_files.add(f"{name}.command.json")

        allowed = command_files | {"netlist.xml"} | _REPORT_FILES | _PURCHASING_FILES
        assets: dict[RepositoryPath, Digest] = {}
        for path in stage.iterdir():
            metadata = path.lstat()
            if not stat.S_ISREG(metadata.st_mode) or path.name not in allowed:
                raise ValueError(f"Unexpected purchasing receipt artifact: {path.name}")
            if path.name in _REPORT_FILES or path.name in report.artifacts:
                continue
            assets[path.name] = digest(path)

        if report.status != "BLOCKED":
            if report.plan is None or "netlist.xml" not in assets:
                raise ValueError("A reviewable parts plan must retain its captured netlist")
            if report.evidence is None or report.evidence.status != "READY_FOR_REVIEW":
                raise ValueError("A reviewable parts plan must retain admitted native evidence")
            if report.evidence.native_summary is None and set(command_files) != {
                path.name for path in stage.iterdir() if path.name.endswith(".command.json")
            }:
                raise ValueError("Fresh capture command files differ from the evidence report")
        for name, command in commands.items():
            artifact = stage / f"{name}.command.json"
            if artifact.exists() and read_model(artifact, CommandEvidence) != command:
                raise ValueError(f"Native command file differs from the report: {name}")
        return freeze_path_digest_inventory(assets)

    def _verify_projection(self, report: PurchasingReport) -> None:
        if self.capture_error is not None:
            raise _PartsInputsChanged(self.capture_error)
        if self.source_hashes is None or self.input_hashes is None:
            raise _PartsInputsChanged("Project inputs were not captured before parts planning")
        if report.plan is None or report.evidence is None:
            raise _PartsInputsChanged("Purchasing plan or admitted native evidence is missing")
        if report.source_hashes != self.source_hashes or report.input_hashes != self.input_hashes:
            raise _PartsInputsChanged("The report does not match the captured project inputs")

        try:
            current_sources = resolve_electrical_project_context(
                self.root, self.request.project_id
            ).source_hashes
            current_inputs = self.operations.input_hashes(
                self.root,
                self.request.project_id,
                self.request.requested_preferences,
            )
        except (OSError, ValueError, TypeError, KeyError) as error:
            raise _PartsInputsChanged(str(error)) from error
        if current_sources != self.source_hashes:
            raise _PartsInputsChanged("Project source changed before order-review publication")
        if current_inputs != self.input_hashes:
            raise _PartsInputsChanged(
                "Catalog, project configuration or purchasing preferences changed before publication"
            )

        selected_summary = _native_summary_path(self.root, self.request)
        if selected_summary is not None and not native_netlist_evidence_matches(
            selected_summary, self.native_identity
        ):
            raise _PartsInputsChanged(
                "Saved native summary, netlist or command evidence changed before publication"
            )
        netlist = self.publication.staging_directory / "netlist.xml"
        if (
            report.netlist_sha256 is None
            or not netlist.is_file()
            or digest(netlist) != report.netlist_sha256
            or report.evidence.netlist_sha256 != report.netlist_sha256
        ):
            raise _PartsInputsChanged("Retained native netlist changed before publication")

    def _blocked(self, report: PurchasingReport, reason: str) -> PurchasingReport:
        self._remove_order_files()
        issues = tuple(dict.fromkeys((*report.issues, reason)))
        return report.model_copy(
            update={"status": "BLOCKED", "plan": None, "artifacts": (), "issues": issues}
        )

    def _remove_order_files(self) -> None:
        for name in _PURCHASING_FILES:
            (self.publication.staging_directory / name).unlink(missing_ok=True)

    def _verify_serialization(self, report: PurchasingReport) -> None:
        stage = self.publication.staging_directory
        if report.receipt_dir != str(self.publication.output_directory):
            raise ValueError("Purchasing report does not name its final receipt directory")
        if report.evidence is not None and report.evidence.receipt_dir != str(
            self.publication.output_directory
        ):
            raise ValueError("Nested contract evidence does not name its final receipt directory")
        if read_model(stage / "report.json", PurchasingReport) != report:
            raise ValueError("Serialized purchasing report differs from the bound report")
        if (stage / "report.txt").read_bytes() != (
            self.operations.text_report(report) + "\n"
        ).encode("utf-8"):
            raise ValueError("Serialized purchasing text differs from the bound report")
        if (stage / "index.html").read_bytes() != render_html(report).encode("utf-8"):
            raise ValueError("Serialized purchasing page differs from the bound report")

        expected_csv: dict[PurchasingCsvArtifactName, str] = {}
        if report.plan is not None:
            expected_csv = dict(review_csv_contents(report.plan).files())
        if report.status == "BLOCKED" and (report.plan is not None or report.artifacts):
            raise ValueError("Blocked purchasing receipts cannot expose an order plan or CSV")
        if set(report.artifacts) != set(expected_csv):
            raise ValueError("Purchasing artifact list differs from the typed plan")
        for name, content in expected_csv.items():
            if (stage / name).read_bytes() != content.encode("utf-8"):
                raise ValueError(f"Purchasing CSV differs from the typed plan: {name}")

        manifest = read_model(stage / "parts-artifacts.json", PartsOutputManifest)
        expected_manifest = PartsOutputManifest(
            report_sha256=digest(stage / "report.json"),
            artifacts_sha256={
                name: digest(stage / name)
                for name in ("index.html", "report.txt", *report.artifacts)
            },
        )
        if manifest != expected_manifest:
            raise ValueError("Purchasing artifact manifest differs from the exact report outputs")

        expected_names = set(self.captured_assets) | set(_REPORT_FILES) | set(report.artifacts)
        actual_names: set[str] = set()
        for path in stage.iterdir():
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError(f"Purchasing receipt contains a non-file artifact: {path.name}")
            actual_names.add(path.name)
        if actual_names != expected_names:
            raise ValueError(
                "Purchasing receipt file inventory differs from its captured inventory"
            )
        for name, expected_digest in self.captured_assets.items():
            if digest(stage / name) != expected_digest:
                raise ValueError(f"Captured native evidence changed before publication: {name}")
        if (
            report.netlist_sha256 is not None
            and "netlist.xml" in self.captured_assets
            and self.captured_assets["netlist.xml"] != report.netlist_sha256
        ):
            raise ValueError("Retained netlist differs from the purchasing report digest")


def publish_parts_order_review(
    root: Path,
    request: PartsPreparationRequest,
    operations: PartsPreparationOperations,
    *,
    runner: NetlistRunner,
) -> PurchasingReport:
    """Run CLI, MCP and local-assistant order reviews through staged publication."""
    root = root.resolve()
    output = operations.planned_receipt(root, request.project_id, request.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    normalized = request.model_copy(update={"output": output})

    def evidence_factory(
        publication: StagedReceiptDirectory,
    ) -> PartsPreparationFreshnessEvidence:
        return PartsPreparationFreshnessEvidence.capture(root, normalized, publication, operations)

    with staged_source_bound_receipt_from_factory(
        root, normalized.project_id, output, evidence_factory
    ) as (publication, evidence):
        report = operations.prepare(
            root,
            normalized.project_id,
            publication.staging_directory,
            runner,
            normalized.native_summary,
            normalized.requested_preferences,
            normalized.boards,
            normalized.spare_percent,
            normalized.spare_minimum,
        )
        evidence.bind(report)
    if evidence.report is None:
        raise ValueError("Purchasing report was not retained after staged publication")
    return evidence.report
