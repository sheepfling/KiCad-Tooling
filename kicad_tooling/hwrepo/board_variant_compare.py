"""Compare two named native schematic and PCB populations from saved evidence."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .artifact_access import artifact_file, read_regular_bytes
from .board_variant_compare_html import render_board_variant_comparison
from .board_variant_compare_models import (
    BoardVariantComparisonReport,
    BoardVariantQuantityChange,
    BoardVariantReferenceChange,
    BoardVariantSide,
    BoardVariantState,
)
from .comparison_change import change_state
from .contract_coach import receipt_directory_path
from .contracts import model_json_bytes, parse_model_text
from .cross_probe_variant import VariantObservation, read_variant_observation
from .findings_view_models import FindingsViewReport
from .native_project_validation_models import ValidationSummary
from .native_summary_binding import validate_native_summary_binding
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_source_hashes import hash_project_sources as hashes
from .report_receipt_access import (
    LoadedReportReceipt,
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory


def _states(observed: VariantObservation) -> dict[str, tuple[str, BoardVariantState]]:
    result: dict[str, tuple[str, BoardVariantState]] = {}
    footprint_assigned = {
        key for key, component in observed.schematic.items() if component.footprint.strip()
    }
    for key in sorted(footprint_assigned | observed.board_all.keys()):
        component = observed.schematic.get(key)
        result[key] = (
            observed.board_all.get(key, observed.schematic_references.get(key, key)),
            BoardVariantState(
                schematic=(
                    "ABSENT"
                    if component is None
                    else "DNP"
                    if key in observed.schematic_dnp
                    else "FITTED"
                ),
                board=(
                    "FITTED"
                    if key in observed.board_fitted
                    else "DNP"
                    if key in observed.board_all
                    else "ABSENT"
                ),
                part_id=component.part_id if component is not None else None,
                value=component.value if component is not None else None,
                footprint=component.footprint if component is not None else None,
            ),
        )
    return result


def _quantities(
    states: Mapping[str, tuple[str, BoardVariantState]],
) -> tuple[dict[tuple[str, str, str], tuple[str, ...]], tuple[str, ...]]:
    groups: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    unresolved: list[str] = []
    for reference, state in states.values():
        if state.board != "FITTED":
            continue
        if (
            state.schematic != "FITTED"
            or state.part_id is None
            or state.value is None
            or state.footprint is None
        ):
            unresolved.append(reference)
            continue
        groups[(state.part_id, state.value, state.footprint)].append(reference)
    return (
        {key: tuple(sorted(refs)) for key, refs in groups.items()},
        tuple(sorted(unresolved)),
    )


def _comparison_report(
    *,
    root: Path,
    project_id: str,
    findings_receipt: LoadedReportReceipt[FindingsViewReport],
    source_hashes: SourceHashInventory,
    before: VariantObservation,
    after: VariantObservation,
    output_directory: Path,
) -> BoardVariantComparisonReport:
    """Project two retained variant observations into the public comparison."""
    old, new = _states(before), _states(after)
    references = tuple(
        BoardVariantReferenceChange(
            reference=(new.get(key) or old[key])[0],
            change=change_state(
                old[key][1] if key in old else None,
                new[key][1] if key in new else None,
            ),
            before=old[key][1] if key in old else None,
            after=new[key][1] if key in new else None,
        )
        for key in sorted(old.keys() | new.keys())
    )
    old_groups, old_unresolved = _quantities(old)
    new_groups, new_unresolved = _quantities(new)
    quantity_scope = (
        "IDENTIFIED_REFERENCES_ONLY"
        if old_unresolved or new_unresolved
        else "ALL_FITTED_REFERENCES"
    )
    quantities = tuple(
        BoardVariantQuantityChange(
            part_id=key[0],
            value=key[1],
            footprint=key[2],
            change=change_state(
                len(old_groups[key]) if key in old_groups else None,
                len(new_groups[key]) if key in new_groups else None,
            ),
            before=len(old_groups.get(key, ())),
            after=len(new_groups.get(key, ())),
            before_references=old_groups.get(key, ()),
            after_references=new_groups.get(key, ()),
        )
        for key in sorted(old_groups.keys() | new_groups.keys())
    )
    issues = (
        (
            (
                "Some fitted PCB references lack a matching fitted schematic part identity; "
                "grouped quantities cover identified references only."
            ),
        )
        if old_unresolved or new_unresolved
        else ()
    )
    return BoardVariantComparisonReport(
        schema_version="2",
        project_id=project_id,
        findings_view=findings_receipt.path.relative_to(root).as_posix(),
        findings_view_sha256=findings_receipt.sha256,
        lint_report=before.lint_path.relative_to(root).as_posix(),
        lint_report_sha256=before.lint_sha256,
        source_hashes=source_hashes,
        before=BoardVariantSide(
            name=before.name,
            evidence_sha256=before.evidence_sha256,
            unresolved_fitted=old_unresolved,
        ),
        after=BoardVariantSide(
            name=after.name,
            evidence_sha256=after.evidence_sha256,
            unresolved_fitted=new_unresolved,
        ),
        references=references,
        quantities=quantities,
        quantity_scope=quantity_scope,
        issues=issues,
        output_directory=str(output_directory),
    )


@dataclass(frozen=True, slots=True)
class BoardVariantComparisonFreshnessEvidence:
    """Captured sources and staged bytes that support one board comparison."""

    root: Path
    project_id: str
    configuration: ProjectConfigurationSources
    source_hashes: SourceHashInventory
    findings_receipt: LoadedReportReceipt[FindingsViewReport]
    summary_path: Path
    summary_sha256: str
    summary: ValidationSummary
    before: VariantObservation
    after: VariantObservation
    report: BoardVariantComparisonReport
    publication: StagedReceiptDirectory

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))

    def verify(self) -> None:
        """Re-read the selected inputs and exact staged output before publication."""
        self.configuration.require_current(self.root, label="Board variant comparison")
        config = self.configuration.config
        if hashes(self.root, config.source_roots) != self.source_hashes:
            raise ValueError("Project source changed during board variant comparison")

        findings_receipt = read_report_receipt(
            self.findings_receipt.path,
            FindingsViewReport,
        )
        findings = findings_receipt.report
        if (
            findings_receipt != self.findings_receipt
            or findings.project_id != self.project_id
            or dict(findings.source_hashes) != self.source_hashes
            or not bind_report_receipt_directory(
                self.root,
                findings.output_directory,
                findings_receipt.path.parent,
            ).matches
        ):
            raise ValueError("Selected findings evidence changed during board variant comparison")

        summary_bytes, _ = read_regular_bytes(self.summary_path, maximum=8 * 1024 * 1024)
        summary_sha256 = hashlib.sha256(summary_bytes).hexdigest()
        if (
            summary_sha256 != self.summary_sha256
            or findings.native_summary_sha256 != self.summary_sha256
        ):
            raise ValueError("Selected native summary changed during board variant comparison")
        summary = parse_model_text(summary_bytes.decode("utf-8"), ValidationSummary)
        if summary != self.summary:
            raise ValueError("Selected native summary changed during board variant comparison")
        validate_native_summary_binding(
            summary,
            config,
            self.source_hashes,
            self.configuration.toolchains_catalog_source,
        )

        netlist_sha = summary.artifacts_sha256.get("netlist.xml")
        current_before = read_variant_observation(
            self.root,
            config,
            self.source_hashes,
            findings,
            self.before.name,
            netlist_sha,
        )
        current_after = read_variant_observation(
            self.root,
            config,
            self.source_hashes,
            findings,
            self.after.name,
            netlist_sha,
        )
        if current_before != self.before or current_after != self.after:
            raise ValueError("Named variant evidence changed during comparison")

        expected = _comparison_report(
            root=self.root,
            project_id=self.project_id,
            findings_receipt=self.findings_receipt,
            source_hashes=self.source_hashes,
            before=self.before,
            after=self.after,
            output_directory=self.publication.output_directory,
        )
        if self.report.model_copy(update={"artifacts_sha256": {}}) != expected:
            raise ValueError("Board variant report differs from its captured observations")
        page_bytes = render_board_variant_comparison(self.report).encode("utf-8")
        expected_artifacts = freeze_path_digest_inventory(
            {"index.html": hashlib.sha256(page_bytes).hexdigest()}
        )
        if self.report.artifacts_sha256 != expected_artifacts:
            raise ValueError("Board variant report has another artifact inventory")

        stage = self.publication.staging_directory
        staged_files = {path.name: path for path in stage.iterdir()}
        if set(staged_files) != {"comparison.json", "index.html"} or any(
            path.is_symlink() or not path.is_file() for path in staged_files.values()
        ):
            raise ValueError("Board variant staged receipt has an unexpected artifact inventory")
        if (stage / "index.html").read_bytes() != page_bytes:
            raise ValueError("Board variant staged page differs from the captured report")
        if (stage / "comparison.json").read_bytes() != model_json_bytes(self.report):
            raise ValueError("Board variant staged report differs from the captured result")


def compare_board_variants(
    root: Path,
    project_id: str,
    findings_view: Path,
    before_variant: str,
    after_variant: str,
    output: Path | None = None,
) -> BoardVariantComparisonReport:
    """Compare saved native variant outputs without claiming a purchasing BOM."""
    if before_variant.casefold() == after_variant.casefold():
        raise ValueError("Select two distinct named KiCad variants")
    root = root.resolve()
    configuration_sources = capture_project_configuration_by_id(root, project_id)
    config = configuration_sources.config
    current = hashes(root, config.source_roots)
    findings_path = selected_report_receipt_path(root, findings_view, "review.json")
    findings_receipt = read_report_receipt(findings_path, FindingsViewReport)
    findings = findings_receipt.report
    if (
        findings.project_id != project_id
        or dict(findings.source_hashes) != current
        or not bind_report_receipt_directory(
            root, findings.output_directory, findings_path.parent
        ).matches
    ):
        raise ValueError("Select a current findings view for the same project source")
    summary_path = artifact_file(root, findings.native_summary)
    summary_bytes, _ = read_regular_bytes(summary_path, maximum=8 * 1024 * 1024)
    summary_sha256 = hashlib.sha256(summary_bytes).hexdigest()
    if summary_sha256 != findings.native_summary_sha256:
        raise ValueError("Findings native summary changed")
    summary = parse_model_text(summary_bytes.decode("utf-8"), ValidationSummary)
    validate_native_summary_binding(
        summary,
        config,
        current,
        configuration_sources.toolchains_catalog_source,
    )
    netlist_sha = summary.artifacts_sha256.get("netlist.xml")
    before = read_variant_observation(root, config, current, findings, before_variant, netlist_sha)
    after = read_variant_observation(root, config, current, findings, after_variant, netlist_sha)
    target = output or Path("build/board-variant-comparison") / f"{project_id}-{uuid4().hex[:12]}"
    directory = receipt_directory_path(root, target)
    report = _comparison_report(
        root=root,
        project_id=project_id,
        findings_receipt=findings_receipt,
        source_hashes=current,
        before=before,
        after=after,
        output_directory=directory,
    )
    page_bytes = render_board_variant_comparison(report).encode("utf-8")
    report = report.model_copy(
        update={
            "artifacts_sha256": freeze_path_digest_inventory(
                {"index.html": hashlib.sha256(page_bytes).hexdigest()}
            )
        }
    )
    summary = parse_model_text(summary_bytes.decode("utf-8"), ValidationSummary)

    def evidence_factory(
        publication: StagedReceiptDirectory,
    ) -> BoardVariantComparisonFreshnessEvidence:
        if publication.output_directory != directory:
            raise ValueError("Staged board variant path differs from the planned receipt")
        return BoardVariantComparisonFreshnessEvidence(
            root=root,
            project_id=project_id,
            configuration=configuration_sources,
            source_hashes=current,
            findings_receipt=findings_receipt,
            summary_path=summary_path,
            summary_sha256=summary_sha256,
            summary=summary,
            before=before,
            after=after,
            report=report,
            publication=publication,
        )

    with staged_source_bound_receipt_from_factory(
        root,
        project_id,
        target,
        evidence_factory,
    ) as (publication, _evidence):
        stage = publication.staging_directory
        (stage / "index.html").write_bytes(page_bytes)
        (stage / "comparison.json").write_bytes(model_json_bytes(report))
    return report
