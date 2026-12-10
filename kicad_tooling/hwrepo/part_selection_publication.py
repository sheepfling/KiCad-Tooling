"""Stage reviewed-part selection receipts around their source-edit transaction."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .contract_coach import receipt_directory_path
from .contracts import model_json_bytes
from .part_picker_view import render_selection, save_selection, selection_text
from .part_selection_models import PartSelectionMap, PartSelectionReport


@dataclass(slots=True)
class StagedPartSelectionReceipt:
    """Fresh output reservation paired with a private sibling staging directory."""

    output_directory: Path
    staging_directory: Path
    published: bool = False

    def write(
        self,
        report: PartSelectionReport,
        *,
        selection_diff: str,
        locked_map: PartSelectionMap | None,
    ) -> None:
        expected_files = [
            ("selection.diff", selection_diff.encode("utf-8")),
            ("report.json", (report.model_dump_json(indent=2) + "\n").encode("utf-8")),
            ("report.txt", (selection_text(report) + "\n").encode("utf-8")),
            ("index.html", render_selection(report).encode("utf-8")),
        ]
        if locked_map is not None:
            expected_files.append(("selection-locked.json", model_json_bytes(locked_map)))
        (self.staging_directory / "selection.diff").write_bytes(expected_files[0][1])
        if locked_map is not None:
            (self.staging_directory / "selection-locked.json").write_bytes(
                model_json_bytes(locked_map)
            )
        save_selection(self.staging_directory, report)
        actual_names = tuple(sorted(path.name for path in self.staging_directory.iterdir()))
        if actual_names != tuple(sorted(name for name, _ in expected_files)):
            raise ValueError("Part-selection receipt contains an unexpected artifact inventory")
        for name, expected in expected_files:
            path = self.staging_directory / name
            if not path.is_file() or path.read_bytes() != expected:
                raise ValueError(f"Part-selection receipt artifact changed while writing: {name}")

    def publish(self) -> None:
        """Replace the empty reservation with the complete staged receipt."""
        if self.published:
            raise RuntimeError("Part-selection receipt was already published")
        self.output_directory.rmdir()
        _replace_staged_receipt(self.staging_directory, self.output_directory)
        self.published = True


def _replace_staged_receipt(staging_directory: Path, output_directory: Path) -> None:
    staging_directory.replace(output_directory)


@contextmanager
def staged_part_selection_receipt(
    root: Path, output: Path
) -> Generator[StagedPartSelectionReceipt, None, None]:
    """Publish a complete selection receipt, cleaning both paths on failure."""
    root = root.resolve()
    output_directory = receipt_directory_path(root, output)
    if output_directory == root / "build":
        raise ValueError("Part-selection receipts require a new directory below ignored build/")
    if output_directory.exists():
        if not output_directory.is_dir() or any(output_directory.iterdir()):
            raise ValueError("Part selection requires a new empty receipt directory")
    else:
        output_directory.parent.mkdir(parents=True, exist_ok=True)
        output_directory.mkdir()

    staging_directory: Path | None = None
    try:
        staging_directory = Path(
            tempfile.mkdtemp(prefix=".part-selection-", dir=output_directory.parent)
        )
        publication = StagedPartSelectionReceipt(output_directory, staging_directory)
        yield publication
        if not publication.published:
            publication.publish()
    except BaseException:
        if staging_directory is not None:
            shutil.rmtree(staging_directory, ignore_errors=True)
        shutil.rmtree(output_directory, ignore_errors=True)
        raise


def publish_blocked_selection_report(
    root: Path, output: Path, report: PartSelectionReport
) -> PartSelectionReport:
    """Retain a blocked result after an unsuccessful selection or source edit."""
    with staged_part_selection_receipt(root, output) as publication:
        report = report.model_copy(update={"receipt_dir": str(publication.output_directory)})
        publication.write(report, selection_diff="", locked_map=None)
    return report
