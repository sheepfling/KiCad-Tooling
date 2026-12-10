"""Resume catalogued CAD model synchronization from schematic part identities."""

from __future__ import annotations

import tempfile
from pathlib import Path

from .part_cad import read_cad_components
from .part_picker import selection
from .part_selection_models import PartSelectionAssignment, PartSelectionMap, PartSelectionReport
from .part_selection_publication import publish_blocked_selection_report
from .part_selection_sources import (
    capture_part_cad_source_snapshot,
    read_parts_catalog,
)
from .project_configuration_sources import capture_project_configuration_by_id


def resume_selection(root: Path, project_id: str, output: Path) -> PartSelectionReport:
    """Preview model synchronization using only already selected schematic PART_IDs."""
    root = root.resolve()
    try:
        source_snapshot = capture_part_cad_source_snapshot(root, project_id)
        before = source_snapshot.preconditions
        configuration_sources = source_snapshot.project_configuration_sources or (
            capture_project_configuration_by_id(root, project_id)
        )
        parts = {part.id: part for part in read_parts_catalog(root, configuration_sources).parts}
        assignments = tuple(
            PartSelectionAssignment(reference=component.reference, part_id=component.part_id)
            for component in read_cad_components(
                root,
                project_id,
                project_configuration_sources=configuration_sources,
            )
            if not component.dnp
            and not component.exclude_from_bom
            and component.part_id is not None
            and component.part_id in parts
            and parts[component.part_id].cad is not None
        )
        if not assignments:
            raise ValueError(
                "No fitted schematic PART_ID has a reviewed CAD binding; choose parts in --picker first"
            )
        spec = PartSelectionMap(
            project_id=project_id, preconditions=before, assignments=assignments
        )
        # The map is input to selection, so keep it outside the new empty receipt.
        with tempfile.TemporaryDirectory(prefix=".part-sync-", dir=root / "build") as temporary:
            path = Path(temporary) / "selection.json"
            path.write_text(spec.model_dump_json(indent=2) + "\n", encoding="utf-8")
            return selection(
                root,
                project_id,
                path,
                output,
                project_configuration_sources=configuration_sources,
            )
    except (OSError, ValueError, TypeError) as error:
        blocked = PartSelectionReport(
            status="BLOCKED", project_id=project_id, issues=(str(error),), receipt_dir=str(output)
        )
        try:
            return publish_blocked_selection_report(root, output, blocked)
        except (OSError, ValueError, TypeError) as publication_error:
            return blocked.model_copy(
                update={
                    "issues": (
                        *blocked.issues,
                        f"Could not retain blocked selection receipt: {publication_error}",
                    )
                }
            )
