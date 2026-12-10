"""Source freshness and staged publication for named-variant parts reviews."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .artifact_access import read_regular_bytes
from .contracts import model_json_bytes, parse_model_text, read_model
from .cross_probe import build_cross_probe_request
from .cross_probe_html import render_cross_probe
from .cross_probe_models import CrossProbeReport
from .cross_probe_operation_models import CrossProbeBuildRequest
from .cross_probe_variant import VariantObservation, read_variant_observation
from .evidence import digest
from .findings_view_models import FindingsViewReport
from .native_project_validation_models import ValidationSummary
from .native_summary_binding import validate_native_summary_binding
from .part_catalog_models import PartsCatalog
from .parts_receipts import read_parts_receipt
from .project_configuration_sources import ProjectConfigurationSources
from .project_source_hashes import (
    compare_source_inventory_freshness,
)
from .project_source_hashes import (
    hash_project_sources as hashes,
)
from .purchasing_models import PurchasingPlan, PurchasingReport
from .purchasing_review_csv import review_csv_contents, review_csv_text, write_csvs
from .report_receipt_access import (
    LoadedReportReceipt,
    bind_report_receipt_directory,
    read_report_receipt,
)
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import (
    SourceHashComparisonMode,
    SourceHashInventory,
    freeze_path_digest_inventory,
)
from .variant_parts_population import prepare_variant_purchasing_plan
from .variant_parts_review_html import render_variant_parts_review
from .variant_parts_review_models import VariantPartsReviewReport, VariantPopulationIssue


@dataclass(frozen=True, slots=True)
class VariantPartsReviewInputs:
    """Exact current-source receipts and observations used by one variant review."""

    root: Path
    project_id: str
    configuration: ProjectConfigurationSources
    source_hashes: SourceHashInventory
    parts_receipt: LoadedReportReceipt[PurchasingReport]
    findings_receipt: LoadedReportReceipt[FindingsViewReport]
    summary_path: Path
    summary_sha256: str
    summary: ValidationSummary
    catalog_path: Path
    catalog_sha256: str
    catalog: PartsCatalog
    observation: VariantObservation
    purchase_plan: PurchasingPlan
    unresolved: tuple[VariantPopulationIssue, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))

    def verify(self) -> None:
        """Reopen every selected source and reproduce the reconciled plan."""
        self.configuration.require_current(self.root, label="Variant parts review")
        config = self.configuration.config
        if hashes(self.root, config.source_roots) != self.source_hashes:
            raise ValueError("Project source changed during variant parts review")

        parts_receipt = read_parts_receipt(self.root, self.parts_receipt.path, self.project_id)
        findings_receipt = read_report_receipt(self.findings_receipt.path, FindingsViewReport)
        if parts_receipt != self.parts_receipt:
            raise ValueError("Selected parts receipt changed during variant parts review")
        if findings_receipt != self.findings_receipt:
            raise ValueError("Selected findings evidence changed during variant parts review")
        parts = parts_receipt.report
        findings = findings_receipt.report
        if (
            dict(parts.source_hashes) != self.source_hashes
            or dict(findings.source_hashes) != self.source_hashes
            or findings.project_id != self.project_id
            or not bind_report_receipt_directory(
                self.root, findings.output_directory, findings_receipt.path.parent
            ).matches
        ):
            raise ValueError("Parts and findings receipts no longer match current project sources")
        freshness = compare_source_inventory_freshness(
            self.root,
            self.source_hashes,
            parts.input_hashes,
            mode=SourceHashComparisonMode.EXPECTED_PATHS,
        )
        if freshness.message is not None:
            raise ValueError(f"Parts catalog or preferences are stale: {freshness.message}")
        if parts.plan is None:
            raise ValueError("Parts receipt has no BOM plan")

        summary_bytes, _ = read_regular_bytes(self.summary_path, maximum=8 * 1024 * 1024)
        summary_sha256 = hashlib.sha256(summary_bytes).hexdigest()
        if (
            summary_sha256 != self.summary_sha256
            or findings.native_summary_sha256 != self.summary_sha256
        ):
            raise ValueError("Selected findings evidence changed during variant parts review")
        summary = parse_model_text(summary_bytes.decode("utf-8"), ValidationSummary)
        if summary != self.summary:
            raise ValueError("Selected native summary changed during variant parts review")
        validate_native_summary_binding(
            summary,
            config,
            self.source_hashes,
            self.configuration.toolchains_catalog_source,
        )

        if digest(self.catalog_path) != self.catalog_sha256:
            raise ValueError("Parts catalog changed during variant parts review")
        if read_model(self.catalog_path, PartsCatalog) != self.catalog:
            raise ValueError("Parts catalog contents changed during variant parts review")
        current_observation = read_variant_observation(
            self.root,
            config,
            self.source_hashes,
            findings,
            self.observation.name,
            summary.artifacts_sha256.get("netlist.xml"),
        )
        if current_observation != self.observation:
            raise ValueError("Named variant evidence changed during parts review")
        expected_plan, expected_unresolved = prepare_variant_purchasing_plan(
            current_observation,
            self.catalog,
            parts.plan.preferences,
            self.configuration.project.component_identity.part_ids,
        )
        if expected_plan != self.purchase_plan or expected_unresolved != self.unresolved:
            raise ValueError("Variant purchasing plan changed during parts review")


def _unresolved_csv(unresolved: tuple[VariantPopulationIssue, ...]) -> bytes:
    rows = (("Reference", "Reason"),) + tuple((item.reference, item.reason) for item in unresolved)
    return review_csv_text(rows).encode("utf-8")


def _bound_navigation(
    navigation: CrossProbeReport, publication: StagedReceiptDirectory
) -> CrossProbeReport:
    """Rebind a nested navigation report from its private stage to its final path."""
    stage = publication.staging_directory / "navigation"
    destination = publication.output_directory / "navigation"
    if not stage.is_dir() or stage.is_symlink():
        raise ValueError("Variant parts navigation receipt is missing its staged directory")
    report = navigation.model_copy(update={"output_directory": str(destination)})
    page_bytes = render_cross_probe(report).encode("utf-8")
    artifact_hashes = dict(report.artifacts_sha256)
    if "index.html" not in artifact_hashes:
        raise ValueError("Variant parts navigation has no rendered page inventory")
    artifact_hashes["index.html"] = hashlib.sha256(page_bytes).hexdigest()
    report = report.model_copy(
        update={"artifacts_sha256": freeze_path_digest_inventory(artifact_hashes)}
    )
    page_bytes = render_cross_probe(report).encode("utf-8")
    if report.artifacts_sha256["index.html"] != hashlib.sha256(page_bytes).hexdigest():
        raise ValueError("Variant parts navigation page changed while rebinding its path")
    (stage / "index.html").write_bytes(page_bytes)
    (stage / "cross-probe.json").write_bytes(model_json_bytes(report))
    return report


@dataclass(frozen=True, slots=True)
class VariantPartsReviewFreshnessEvidence:
    """Recheck the captured inputs and complete nested staged receipt."""

    inputs: VariantPartsReviewInputs
    report: VariantPartsReviewReport
    navigation: CrossProbeReport
    publication: StagedReceiptDirectory

    @property
    def root(self) -> Path:
        return self.inputs.root

    def verify(self) -> None:
        """Validate current evidence, rendered content, and exact output inventory."""
        self.inputs.verify()
        root = self.inputs.root
        final = self.publication.output_directory
        navigation_path = final / "navigation" / "cross-probe.json"
        expected_navigation_path = navigation_path.relative_to(root).as_posix()
        observation = self.inputs.observation
        parts_receipt = self.inputs.parts_receipt
        findings_receipt = self.inputs.findings_receipt
        report_bindings = (
            ("project_id", self.report.project_id == self.inputs.project_id),
            ("assembly_variant", self.report.assembly_variant == observation.name),
            (
                "parts_report",
                self.report.parts_report == parts_receipt.path.relative_to(root).as_posix(),
            ),
            ("parts_report_sha256", self.report.parts_report_sha256 == parts_receipt.sha256),
            (
                "findings_view",
                self.report.findings_view == findings_receipt.path.relative_to(root).as_posix(),
            ),
            ("findings_view_sha256", self.report.findings_view_sha256 == findings_receipt.sha256),
            (
                "lint_report",
                self.report.lint_report == observation.lint_path.relative_to(root).as_posix(),
            ),
            ("lint_report_sha256", self.report.lint_report_sha256 == observation.lint_sha256),
            (
                "parts_catalog",
                self.report.parts_catalog
                == self.inputs.configuration.registry.registry.catalogs.parts,
            ),
            (
                "parts_catalog_sha256",
                self.report.parts_catalog_sha256 == self.inputs.catalog_sha256,
            ),
            ("source_hashes", self.report.source_hashes == self.inputs.source_hashes),
            (
                "variant_evidence_sha256",
                self.report.variant_evidence_sha256 == observation.evidence_sha256,
            ),
            ("plan", self.report.plan == self.inputs.purchase_plan),
            ("unresolved", self.report.unresolved == self.inputs.unresolved),
            ("navigation_report", self.report.navigation_report == expected_navigation_path),
            ("output_directory", self.report.output_directory == str(final)),
        )
        mismatches = tuple(name for name, matches in report_bindings if not matches)
        if mismatches:
            raise ValueError(
                "Variant parts report does not match its captured inputs: " + ", ".join(mismatches)
            )
        if (
            self.navigation.project_id != self.report.project_id
            or self.navigation.parts_report != self.report.parts_report
            or self.navigation.parts_report_sha256 != self.report.parts_report_sha256
            or self.navigation.findings_view != self.report.findings_view
            or self.navigation.findings_view_sha256 != self.report.findings_view_sha256
            or self.navigation.source_hashes != self.inputs.source_hashes
            or self.navigation.variant_scope != "NAMED_OBSERVED"
            or self.navigation.assembly_variant != observation.name
            or self.navigation.variant_lint_report != self.report.lint_report
            or self.navigation.variant_lint_report_sha256 != self.report.lint_report_sha256
            or self.navigation.variant_evidence_sha256 != observation.evidence_sha256
            or self.navigation.output_directory != str(final / "navigation")
        ):
            raise ValueError("Nested navigation report does not match the selected variant")

        csv_contents = review_csv_contents(self.report.plan).files()
        expected_top_files: dict[str, bytes] = {
            name: content.encode("utf-8") for name, content in csv_contents
        }
        expected_top_files["unresolved.csv"] = _unresolved_csv(self.report.unresolved)
        expected_top_files["index.html"] = render_variant_parts_review(
            self.report, self.navigation
        ).encode("utf-8")
        expected_top_hashes = freeze_path_digest_inventory(
            {
                name: hashlib.sha256(content).hexdigest()
                for name, content in expected_top_files.items()
            }
        )
        if self.report.artifacts_sha256 != expected_top_hashes:
            raise ValueError("Variant parts report has another top-level artifact inventory")

        stage = self.publication.staging_directory
        staged_entries = {path.name: path for path in stage.iterdir()}
        if set(staged_entries) != {*expected_top_files, "variant-parts.json", "navigation"}:
            raise ValueError("Variant parts staged receipt has an unexpected top-level inventory")
        nav_directory = staged_entries["navigation"]
        if nav_directory.is_symlink() or not nav_directory.is_dir():
            raise ValueError("Variant parts navigation stage is not a regular directory")
        for name, content in expected_top_files.items():
            path = staged_entries[name]
            if path.is_symlink() or not path.is_file() or path.read_bytes() != content:
                raise ValueError(f"Variant parts staged artifact changed: {name}")
        report_path = staged_entries["variant-parts.json"]
        if (
            report_path.is_symlink()
            or not report_path.is_file()
            or report_path.read_bytes() != model_json_bytes(self.report)
        ):
            raise ValueError("Variant parts staged report differs from the captured result")

        expected_navigation_files = {
            *self.navigation.artifacts_sha256,
            "cross-probe.json",
        }
        nav_paths = tuple(nav_directory.rglob("*"))
        actual_navigation_files = {
            path.relative_to(nav_directory).as_posix() for path in nav_paths if path.is_file()
        }
        if actual_navigation_files != expected_navigation_files or any(
            path.is_symlink() or not (path.is_file() or path.is_dir()) for path in nav_paths
        ):
            raise ValueError("Variant parts navigation has an unexpected artifact inventory")
        navigation_page = render_cross_probe(self.navigation).encode("utf-8")
        if (
            self.navigation.artifacts_sha256.get("index.html")
            != hashlib.sha256(navigation_page).hexdigest()
        ):
            raise ValueError("Variant parts navigation report has another page digest")
        for name, expected_sha256 in self.navigation.artifacts_sha256.items():
            path = nav_directory / name
            if path.is_symlink() or not path.is_file() or digest(path) != expected_sha256:
                raise ValueError(f"Variant parts navigation artifact changed: {name}")
            if name == "index.html" and path.read_bytes() != navigation_page:
                raise ValueError("Variant parts navigation page differs from its report")
        navigation_report_path = nav_directory / "cross-probe.json"
        navigation_report_bytes = model_json_bytes(self.navigation)
        if (
            navigation_report_path.is_symlink()
            or not navigation_report_path.is_file()
            or navigation_report_path.read_bytes() != navigation_report_bytes
            or self.report.navigation_report_sha256
            != hashlib.sha256(navigation_report_bytes).hexdigest()
        ):
            raise ValueError("Variant parts navigation receipt changed")


def publish_variant_parts_review(
    inputs: VariantPartsReviewInputs,
    output: Path | None = None,
) -> VariantPartsReviewReport:
    """Build and atomically publish the complete variant review receipt."""
    root = inputs.root
    project_id = inputs.project_id
    observation = inputs.observation
    target = output or Path("build/variant-parts") / f"{project_id}-{uuid4().hex[:12]}"

    def evidence_factory(
        publication: StagedReceiptDirectory,
    ) -> VariantPartsReviewFreshnessEvidence:
        stage = publication.staging_directory
        navigation = build_cross_probe_request(
            root,
            CrossProbeBuildRequest(
                project_id=project_id,
                parts_report=inputs.parts_receipt.path,
                findings_view=inputs.findings_receipt.path,
                output=stage / "navigation",
                assembly_variant=observation.name,
            ),
        )
        if (
            navigation.variant_evidence_sha256 != observation.evidence_sha256
            or navigation.assembly_variant != observation.name
        ):
            raise ValueError("Navigation uses different native variant evidence")
        navigation = _bound_navigation(navigation, publication)
        staged_navigation_path = stage / "navigation" / "cross-probe.json"
        navigation_path = publication.output_directory / "navigation" / "cross-probe.json"

        write_csvs(stage, inputs.purchase_plan)
        unresolved_bytes = _unresolved_csv(inputs.unresolved)
        (stage / "unresolved.csv").write_bytes(unresolved_bytes)
        report = VariantPartsReviewReport(
            project_id=project_id,
            assembly_variant=observation.name,
            parts_report=inputs.parts_receipt.path.relative_to(root).as_posix(),
            parts_report_sha256=inputs.parts_receipt.sha256,
            findings_view=inputs.findings_receipt.path.relative_to(root).as_posix(),
            findings_view_sha256=inputs.findings_receipt.sha256,
            lint_report=observation.lint_path.relative_to(root).as_posix(),
            lint_report_sha256=observation.lint_sha256,
            parts_catalog=inputs.configuration.registry.registry.catalogs.parts,
            parts_catalog_sha256=inputs.catalog_sha256,
            source_hashes=inputs.source_hashes,
            variant_evidence_sha256=observation.evidence_sha256,
            plan=inputs.purchase_plan,
            unresolved=inputs.unresolved,
            navigation_report=navigation_path.relative_to(root).as_posix(),
            navigation_report_sha256=digest(staged_navigation_path),
            output_directory=str(publication.output_directory),
        )
        page_bytes = render_variant_parts_review(report, navigation).encode("utf-8")
        (stage / "index.html").write_bytes(page_bytes)
        artifact_hashes = freeze_path_digest_inventory(
            {
                path.name: digest(path)
                for path in stage.iterdir()
                if path.is_file() and path.name != "variant-parts.json"
            }
            | {"index.html": hashlib.sha256(page_bytes).hexdigest()}
        )
        report = report.model_copy(update={"artifacts_sha256": artifact_hashes})
        page_bytes = render_variant_parts_review(report, navigation).encode("utf-8")
        if report.artifacts_sha256["index.html"] != hashlib.sha256(page_bytes).hexdigest():
            raise ValueError("Variant parts page changed while its artifact inventory was built")
        (stage / "index.html").write_bytes(page_bytes)
        (stage / "variant-parts.json").write_bytes(model_json_bytes(report))
        return VariantPartsReviewFreshnessEvidence(
            inputs=inputs,
            report=report,
            navigation=navigation,
            publication=publication,
        )

    with staged_source_bound_receipt_from_factory(root, project_id, target, evidence_factory) as (
        _,
        evidence,
    ):
        return evidence.report
