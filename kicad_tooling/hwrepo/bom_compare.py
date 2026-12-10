"""Source-bound comparison of two saved parts planning receipts."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .bom_compare_models import (
    BomComparisonReport,
    BomQuantityDifference,
    BomQuantityState,
    BomReferenceDifference,
    BomReferenceState,
)
from .comparison_change import change_state
from .contract_coach import receipt_directory_path
from .contracts import model_json_bytes
from .evidence import digest
from .parts_receipts import read_parts_receipt
from .purchasing_models import PurchasingPlan, PurchasingReport
from .report_receipt_access import LoadedReportReceipt
from .selection import resolve_project
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import freeze_path_digest_inventory


def _references(plan: PurchasingPlan) -> dict[str, BomReferenceState]:
    line_by_reference: dict[str, str] = {}
    revision_by_reference: dict[str, str] = {}
    for line in plan.lines:
        for reference in line.references:
            if reference in line_by_reference:
                raise ValueError(f"Parts plan repeats fitted reference {reference}")
            line_by_reference[reference] = line.part_id
            revision_by_reference[reference] = line.revision
    result: dict[str, BomReferenceState] = {}
    for component in plan.components:
        reference = component.reference
        if reference in result:
            raise ValueError(f"Parts plan repeats component reference {reference}")
        issue_codes = tuple(
            sorted({finding.code for finding in plan.findings if reference in finding.references})
        )
        population = (
            "DNP"
            if component.dnp
            else "EXCLUDED"
            if component.exclude_from_bom
            else "FITTED"
            if reference in line_by_reference
            else "UNRESOLVED"
        )
        result[reference] = BomReferenceState(
            part_id=component.part_id,
            revision=revision_by_reference.get(reference),
            population=population,
            value=component.value,
            footprint=component.footprint,
            issue_codes=issue_codes,
        )
    if set(line_by_reference) - set(result):
        raise ValueError("Parts plan has a line for an unknown component reference")
    return result


def _quantities(plan: PurchasingPlan) -> dict[tuple[str, str], BomQuantityState]:
    result: dict[tuple[str, str], BomQuantityState] = {}
    for line in plan.lines:
        key = (line.part_id, line.revision)
        if key in result:
            raise ValueError(f"Parts plan repeats quantity line for {key}")
        result[key] = BomQuantityState(
            references=line.references,
            per_board=line.per_board,
            required=line.required,
            spares=line.spares,
            quantity=line.quantity,
        )
    return result


def _has_complete_quantity_coverage(plan: PurchasingPlan) -> bool:
    """Require every fitted reference to map once to a coherent saved line."""
    fitted = {
        component.reference: component
        for component in plan.components
        if not component.dnp and not component.exclude_from_bom
    }
    if len(fitted) != sum(
        not component.dnp and not component.exclude_from_bom for component in plan.components
    ):
        return False

    covered: set[str] = set()
    for line in plan.lines:
        if (
            not line.references
            or len(set(line.references)) != len(line.references)
            or line.per_board != len(line.references)
        ):
            return False
        required = line.per_board * plan.preferences.boards
        expected_spares = max(
            (required * plan.preferences.spare_percent + 99) // 100,
            plan.preferences.spare_minimum,
        )
        if (
            line.required != required
            or line.spares != expected_spares
            or line.quantity != line.required + line.spares
        ):
            return False
        values: set[str] = set()
        for reference in line.references:
            component = fitted.get(reference)
            if (
                component is None
                or reference in covered
                or component.part_id != line.part_id
                or component.footprint != line.footprint
            ):
                return False
            covered.add(reference)
            values.add(component.value)
        if len(values) != 1:
            return False
    return covered == fitted.keys()


def _compare(
    before: PurchasingPlan,
    after: PurchasingPlan,
) -> tuple[
    tuple[BomReferenceDifference, ...],
    tuple[BomQuantityDifference, ...],
    Literal["AVAILABLE", "INCOMPLETE_PLAN"],
]:
    old_refs, new_refs = _references(before), _references(after)
    references = tuple(
        BomReferenceDifference(
            reference=name,
            change=change_state(old_refs.get(name), new_refs.get(name)),
            before=old_refs.get(name),
            after=new_refs.get(name),
        )
        for name in sorted(old_refs.keys() | new_refs.keys())
    )
    quantity_status: Literal["AVAILABLE", "INCOMPLETE_PLAN"] = (
        "AVAILABLE"
        if _has_complete_quantity_coverage(before) and _has_complete_quantity_coverage(after)
        else "INCOMPLETE_PLAN"
    )
    quantities: tuple[BomQuantityDifference, ...] = ()
    if quantity_status == "AVAILABLE":
        old_lines, new_lines = _quantities(before), _quantities(after)
        quantities = tuple(
            BomQuantityDifference(
                part_id=key[0],
                revision=key[1],
                change=change_state(old_lines.get(key), new_lines.get(key)),
                before=old_lines.get(key),
                after=new_lines.get(key),
            )
            for key in sorted(old_lines.keys() | new_lines.keys())
        )
    return references, quantities, quantity_status


def _state(value: BomReferenceState | None) -> str:
    if value is None:
        return "—"
    identity = f"{value.part_id or 'unresolved'} @ {value.revision or '?'}"
    detail = f"{value.population}; {identity}; {value.value}; {value.footprint}"
    return detail + (f"; issues: {', '.join(value.issue_codes)}" if value.issue_codes else "")


def _reference_table(title: str, items: tuple[BomReferenceDifference, ...]) -> str:
    rows = "".join(
        f"<tr class='{escape(item.change.lower())}'><th>{escape(item.reference)}</th>"
        f"<td>{escape(item.change)}</td><td>{escape(_state(item.before))}</td>"
        f"<td>{escape(_state(item.after))}</td></tr>"
        for item in items
    )
    return (
        f'<section><h2>{escape(title)} · {len(items)}</h2><div class="scroll"><table>'
        "<thead><tr><th>Reference</th><th>Change</th><th>Before</th><th>After</th>"
        f"</tr></thead><tbody>{rows}</tbody></table></div></section>"
    )


def _quantity(value: BomQuantityState | None) -> str:
    if value is None:
        return "—"
    return (
        f"{value.per_board} per board · {value.required} required · "
        f"{value.spares} spares · {value.quantity} total"
    )


def _html(report: BomComparisonReport) -> str:
    changed = sum(item.change != "UNCHANGED" for item in report.references)
    unresolved = tuple(
        item
        for item in report.references
        if any(
            state is not None and state.population == "UNRESOLVED"
            for state in (item.before, item.after)
        )
    )
    excluded = tuple(
        item
        for item in report.references
        if item not in unresolved
        and any(
            state is not None and state.population in {"DNP", "EXCLUDED"}
            for state in (item.before, item.after)
        )
    )
    fitted = tuple(
        item for item in report.references if item not in unresolved and item not in excluded
    )
    reference_tables = "".join(
        (
            _reference_table("Fitted references", fitted),
            _reference_table("Excluded or DNP references", excluded),
            _reference_table("Unresolved references", unresolved),
        )
    )
    quantity_rows = "".join(
        f"<tr><th>{escape(item.part_id)} @ {escape(item.revision)}</th>"
        f"<td>{escape(item.change)}</td>"
        f"<td>{escape(_quantity(item.before))}</td>"
        f"<td>{escape(_quantity(item.after))}</td>"
        f"<td>{escape(', '.join(item.before.references) if item.before else '—')}</td>"
        f"<td>{escape(', '.join(item.after.references) if item.after else '—')}</td></tr>"
        for item in report.quantities
    )
    if report.quantity_comparison_status == "INCOMPLETE_PLAN":
        quantity_section = (
            "<section><h2>Grouped quantities unavailable</h2><p>At least one saved plan "
            "does not map every fitted reference exactly once to a consistent purchasing line. "
            "Reference-level changes remain available.</p></section>"
        )
    else:
        quantity_note = (
            "<p>Coverage status was not recorded in this legacy comparison report.</p>"
            if report.quantity_comparison_status is None
            else ""
        )
        quantity_section = (
            f'<section><h2>Grouped quantities</h2>{quantity_note}<div class="scroll"><table>'
            "<thead><tr><th>Part @ revision</th><th>Change</th><th>Before quantity</th>"
            "<th>After quantity</th><th>Before refs</th><th>After refs</th></tr></thead>"
            f"<tbody>{quantity_rows}</tbody></table></div></section>"
        )
    source_rows = "".join(
        f"<tr><th>{escape(name)}</th>"
        f"<td>{report.before_source_hashes.get(name, '—')}</td>"
        f"<td>{report.after_source_hashes.get(name, '—')}</td></tr>"
        for name in sorted(report.before_source_hashes.keys() | report.after_source_hashes.keys())
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>BOM comparison</title>
<style>body{{font:15px system-ui;color:#24344b;background:#f5f7fa;margin:0;padding:2rem}}
main{{max-width:1200px;margin:auto}}section{{background:white;padding:1.3rem;margin:1rem 0;border-radius:12px}}
table{{border-collapse:collapse;width:100%}}th,td{{padding:.6rem;text-align:left;border-bottom:1px solid #dce3ec}}
td{{overflow-wrap:anywhere}}.changed{{background:#fff7e4}}.added{{background:#e7f6ec}}
.removed{{background:#fff0ee}}.muted{{color:#59697f}}.scroll{{overflow:auto}}</style><main>
<h1>BOM comparison · {escape(report.project_id)}</h1>
<p>{changed} changed references of {len(report.references)}. This comparison is for review only.</p>
<p><a href="comparison.json">Download structured comparison</a></p>
<section><h2>Selected receipts</h2><p>Before: {escape(report.before_receipt)}
({escape(report.before_status)}, SHA-256 {report.before_report_sha256})</p>
<p>After: {escape(report.after_receipt)} ({escape(report.after_status)},
SHA-256 {report.after_report_sha256})</p>
<p>Source paths: {report.source_scope}. Variant identity: not recorded in parts receipts.</p></section>
<section><h2>Source hashes</h2><div class="scroll"><table><thead><tr>
<th>Path</th><th>Before SHA-256</th><th>After SHA-256</th></tr></thead>
<tbody>{source_rows}</tbody></table></div></section>
{reference_tables}
{quantity_section}
</main></html>"""


@dataclass(frozen=True, slots=True)
class BomComparisonFreshnessEvidence:
    """Saved receipts and exact staged bytes selected for one BOM comparison."""

    root: Path
    project_id: str
    before: LoadedReportReceipt[PurchasingReport]
    after: LoadedReportReceipt[PurchasingReport]
    report: BomComparisonReport
    publication: StagedReceiptDirectory

    def verify(self) -> None:
        """Revalidate historical inputs and the complete staged comparison."""
        if self.report.project_id != self.project_id:
            raise ValueError("BOM comparison report belongs to another project")
        if (
            self.report.before_receipt != self.before.path.relative_to(self.root).as_posix()
            or self.report.after_receipt != self.after.path.relative_to(self.root).as_posix()
            or self.report.before_report_sha256 != self.before.sha256
            or self.report.after_report_sha256 != self.after.sha256
            or self.report.before_status != self.before.report.status
            or self.report.after_status != self.after.report.status
            or self.report.before_source_hashes != self.before.report.source_hashes
            or self.report.after_source_hashes != self.after.report.source_hashes
            or self.report.source_scope
            != (
                "SAME_PATHS"
                if self.before.report.source_hashes.keys() == self.after.report.source_hashes.keys()
                else "DIFFERENT_PATHS"
            )
            or self.report.output_directory != str(self.publication.output_directory)
        ):
            raise ValueError("BOM comparison report does not match selected receipts")
        if self.before.report.plan is None or self.after.report.plan is None:
            raise ValueError("Both parts receipts need a BOM plan")
        expected_references, expected_quantities, expected_quantity_status = _compare(
            self.before.report.plan, self.after.report.plan
        )
        if (
            self.report.references != expected_references
            or self.report.quantities != expected_quantities
            or self.report.quantity_comparison_status != expected_quantity_status
        ):
            raise ValueError("BOM comparison report does not match the selected plans")

        if read_parts_receipt(self.root, self.before.path, self.project_id) != self.before:
            raise ValueError("Selected before parts receipt changed during BOM comparison")
        if read_parts_receipt(self.root, self.after.path, self.project_id) != self.after:
            raise ValueError("Selected after parts receipt changed during BOM comparison")

        page_bytes = _html(self.report).encode("utf-8")
        expected_artifacts = freeze_path_digest_inventory(
            {"index.html": hashlib.sha256(page_bytes).hexdigest()}
        )
        if self.report.artifacts_sha256 != expected_artifacts:
            raise ValueError("BOM comparison report has another artifact inventory")
        stage = self.publication.staging_directory
        staged_files = {path.name: path for path in stage.iterdir()}
        if set(staged_files) != {"comparison.json", "index.html"} or any(
            path.is_symlink() or not path.is_file() for path in staged_files.values()
        ):
            raise ValueError("BOM comparison staged receipt has an unexpected artifact inventory")
        if digest(stage / "index.html") != expected_artifacts["index.html"]:
            raise ValueError("BOM comparison staged page changed")
        if (stage / "index.html").read_bytes() != page_bytes:
            raise ValueError("BOM comparison staged page differs from the captured report")
        if (stage / "comparison.json").read_bytes() != model_json_bytes(self.report):
            raise ValueError("BOM comparison staged report differs from the captured result")


def compare_bom(
    root: Path, project_id: str, before: Path, after: Path, output: Path | None = None
) -> BomComparisonReport:
    """Compare saved plans without rerunning capture or asserting current source."""
    root = root.resolve()
    resolve_project(root, project_id)
    old_receipt = read_parts_receipt(root, before, project_id)
    new_receipt = read_parts_receipt(root, after, project_id)
    old_path, old, old_hash = old_receipt.path, old_receipt.report, old_receipt.sha256
    new_path, new, new_hash = new_receipt.path, new_receipt.report, new_receipt.sha256
    if old_path == new_path:
        raise ValueError("Select two distinct parts receipts")
    if old.plan is None or new.plan is None:
        raise ValueError("Both parts receipts need a BOM plan")
    references, quantities, quantity_status = _compare(old.plan, new.plan)
    target = output or Path("build/bom-comparison") / f"{project_id}-{uuid4().hex[:12]}"
    directory = receipt_directory_path(root, target)
    report = BomComparisonReport(
        project_id=project_id,
        before_receipt=old_path.relative_to(root).as_posix(),
        after_receipt=new_path.relative_to(root).as_posix(),
        before_report_sha256=old_hash,
        after_report_sha256=new_hash,
        before_source_hashes=old.source_hashes,
        after_source_hashes=new.source_hashes,
        source_scope="SAME_PATHS"
        if old.source_hashes.keys() == new.source_hashes.keys()
        else "DIFFERENT_PATHS",
        before_status=old.status,
        after_status=new.status,
        references=references,
        quantities=quantities,
        schema_version="2",
        quantity_comparison_status=quantity_status,
        output_directory=str(directory),
    )
    page_bytes = _html(report).encode("utf-8")
    report = report.model_copy(
        update={
            "artifacts_sha256": freeze_path_digest_inventory(
                {"index.html": hashlib.sha256(page_bytes).hexdigest()}
            )
        }
    )
    page_bytes = _html(report).encode("utf-8")
    expected_page_hash = hashlib.sha256(page_bytes).hexdigest()
    if report.artifacts_sha256 != {"index.html": expected_page_hash}:
        raise ValueError("BOM comparison HTML changed while its artifact inventory was built")
    report_bytes = model_json_bytes(report)

    def evidence_factory(
        publication: StagedReceiptDirectory,
    ) -> BomComparisonFreshnessEvidence:
        return BomComparisonFreshnessEvidence(
            root=root,
            project_id=project_id,
            before=old_receipt,
            after=new_receipt,
            report=report,
            publication=publication,
        )

    with staged_source_bound_receipt_from_factory(root, project_id, target, evidence_factory) as (
        publication,
        _evidence,
    ):
        stage = publication.staging_directory
        (stage / "index.html").write_bytes(page_bytes)
        (stage / "comparison.json").write_bytes(report_bytes)
    return report
