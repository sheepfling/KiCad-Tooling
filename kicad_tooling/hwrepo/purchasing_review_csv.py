"""Render and write the CSV artifacts for a purchasing review."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypeAlias

from .purchasing_models import PurchasingPlan

PurchasingCsvArtifactName: TypeAlias = Literal["bom.csv", "digikey.csv"]


@dataclass(frozen=True, slots=True)
class PurchasingReviewCsvContents:
    """Validated contents for the parts review and optional supplier CSVs."""

    bom_csv: str
    digikey_csv: str | None

    def files(self) -> tuple[tuple[PurchasingCsvArtifactName, str], ...]:
        files: list[tuple[PurchasingCsvArtifactName, str]] = [("bom.csv", self.bom_csv)]
        if self.digikey_csv is not None:
            files.append(("digikey.csv", self.digikey_csv))
        return tuple(files)


def safe_spreadsheet_cell(value: str) -> str:
    """Validate source text before placing it in a spreadsheet-readable export."""
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError("CSV text contains a control character; correct the source metadata")
    if value.lstrip().startswith(("=", "+", "-", "@")):
        raise ValueError("CSV text could be a spreadsheet formula; correct the source metadata")
    return value


def review_csv_text(rows: tuple[tuple[str, ...], ...]) -> str:
    """Serialize validated rows using the purchasing review CSV dialect."""
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    for row in rows:
        writer.writerow(tuple(safe_spreadsheet_cell(value) for value in row))
    return stream.getvalue()


def review_csv_contents(purchase_plan: PurchasingPlan) -> PurchasingReviewCsvContents:
    """Render review and optional supplier CSV contents from one validated plan."""
    components = {component.reference: component for component in purchase_plan.components}
    covered: set[str] = set()
    review_rows: list[tuple[str, ...]] = [
        (
            "Reference",
            "Value",
            "Footprint",
            "PART_ID",
            "Manufacturer",
            "MPN",
            "DNP",
            "Exclude from BOM",
            "Per Board",
            "Required",
            "Spares",
            "Order Quantity",
            "Issue Codes",
        )
    ]
    for line in purchase_plan.lines:
        covered.update(line.references)
        issue_codes = "; ".join(
            finding.code
            for finding in purchase_plan.findings
            if not finding.references or set(line.references) & set(finding.references)
        )
        review_rows.append(
            (
                "; ".join(line.references),
                components[line.references[0]].value,
                line.footprint,
                line.part_id,
                line.manufacturer,
                line.mpn,
                "no",
                "no",
                str(line.per_board),
                str(line.required),
                str(line.spares),
                str(line.quantity),
                issue_codes,
            )
        )
    for component in purchase_plan.components:
        if component.reference in covered:
            continue
        issue_codes = "; ".join(
            finding.code
            for finding in purchase_plan.findings
            if not finding.references or component.reference in finding.references
        )
        review_rows.append(
            (
                component.reference,
                component.value,
                component.footprint,
                component.part_id or "",
                "",
                "",
                "yes" if component.dnp else "no",
                "yes" if component.exclude_from_bom else "no",
                "",
                "",
                "",
                "",
                issue_codes,
            )
        )
    digikey_csv: str | None = None
    if purchase_plan.status == "READY_FOR_ORDER_REVIEW":
        if purchase_plan.findings or not purchase_plan.lines:
            raise ValueError("Ready purchasing plan cannot have findings or no order lines")
        order_rows = (("Part Number", "Quantity", "Customer Reference"),) + tuple(
            (line.order_number, str(line.quantity), line.part_id) for line in purchase_plan.lines
        )
        digikey_csv = review_csv_text(order_rows)
    return PurchasingReviewCsvContents(
        bom_csv=review_csv_text(tuple(review_rows)),
        digikey_csv=digikey_csv,
    )


def write_csvs(output_dir: Path, purchase_plan: PurchasingPlan) -> tuple[str, ...]:
    """Write fresh CSVs after all cells validate; never create a partial order file."""
    contents = review_csv_contents(purchase_plan).files()
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, _ in contents:
        if (output_dir / name).exists() or (output_dir / name).is_symlink():
            raise ValueError(f"Refusing to replace existing purchasing output: {name}")
    written: list[Path] = []
    try:
        for name, content in contents:
            path = output_dir / name
            with path.open("x", newline="", encoding="utf-8") as stream:
                written.append(path)
                stream.write(content)
    except OSError:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return tuple(name for name, _ in contents)
