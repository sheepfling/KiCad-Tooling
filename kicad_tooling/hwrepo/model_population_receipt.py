"""Capture and recheck the finalized PLAN receipt that authorizes model edits."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .content_digest import digest_bytes
from .contracts import parse_model_text, read_regular_bytes, repo_path
from .diagnostic_journal_models import DiagnosticJournalMetadata
from .model_primitives import Digest
from .three_d_models import ModelMap, ModelPopulationReport


@dataclass(frozen=True, slots=True)
class ModelPopulationReviewReceipt:
    """Exact report, run metadata, and locked map used to authorize one apply."""

    root: Path
    report_path: Path
    report_bytes: bytes
    report_sha256: Digest
    report: ModelPopulationReport
    metadata_path: Path
    metadata_bytes: bytes
    metadata_sha256: Digest
    metadata: DiagnosticJournalMetadata
    map_path: Path
    map_bytes: bytes
    map_sha256: Digest
    model_map: ModelMap

    def __post_init__(self) -> None:
        for content, expected, label in (
            (self.report_bytes, self.report_sha256, "report"),
            (self.metadata_bytes, self.metadata_sha256, "run metadata"),
            (self.map_bytes, self.map_sha256, "locked map"),
        ):
            if digest_bytes(content) != expected:
                raise ValueError(f"Captured model-population {label} digest is inconsistent")

    @classmethod
    def capture(
        cls,
        root: Path,
        project_id: str,
        spec: ModelMap,
        *,
        map_path: Path | None = None,
        reviewed_plan: ModelPopulationReport | None = None,
    ) -> ModelPopulationReviewReceipt:
        """Require a finalized retained PLAN whose exact locked map matches input."""
        root = root.resolve()
        requested_map_path: Path | None = None
        if reviewed_plan is None:
            if map_path is None:
                raise ValueError("Apply requires a finalized model-population PLAN receipt")
            requested_map_path = _owned_path(root, map_path)
            if requested_map_path.name != "locked-model-map.json":
                raise ValueError("Apply requires the locked map from a finalized PLAN receipt")
            run_directory = requested_map_path.parent
        else:
            run_directory = _owned_path(root, Path(reviewed_plan.run_directory))

        run_relative = run_directory.relative_to(root)
        if not run_relative.parts or run_relative.parts[0] != "build":
            raise ValueError("Model-population PLAN receipt must be under ignored build/")
        report_path = repo_path(root, (run_relative / "model-population.json").as_posix())
        metadata_path = repo_path(root, (run_relative / "run.json").as_posix())
        map_path = repo_path(root, (run_relative / "locked-model-map.json").as_posix())
        if requested_map_path is not None and requested_map_path != map_path:
            raise ValueError("Apply map is not the locked map owned by its PLAN receipt")

        try:
            report_read = read_regular_bytes(report_path)
            metadata_read = read_regular_bytes(metadata_path)
            map_read = read_regular_bytes(map_path)
        except (OSError, ValueError) as exc:
            raise ValueError(f"Model-population PLAN receipt is not finalized: {exc}") from exc
        try:
            report = parse_model_text(report_read.content.decode("utf-8"), ModelPopulationReport)
            metadata = parse_model_text(
                metadata_read.content.decode("utf-8"), DiagnosticJournalMetadata
            )
            model_map = parse_model_text(map_read.content.decode("utf-8"), ModelMap)
        except (UnicodeError, ValueError) as exc:
            raise ValueError(f"Model-population PLAN receipt is invalid: {exc}") from exc

        if reviewed_plan is not None and report != reviewed_plan:
            raise ValueError("Saved model-population PLAN differs from the selected receipt")
        if report.status != "PLAN" or report.project_id != project_id:
            raise ValueError("Apply requires a PLAN receipt for the selected project")
        if report.receipt_error is not None:
            raise ValueError("Model-population PLAN receipt reports a finalization error")
        if report.run_directory != str(run_directory):
            raise ValueError("Model-population PLAN points to a different receipt directory")
        if report.locked_map != str(map_path):
            raise ValueError("Model-population PLAN points to a different locked map")
        if metadata.status != "PLAN" or metadata.project_id != project_id or metadata.root != root:
            raise ValueError("Model-population run metadata does not commit this PLAN receipt")
        if model_map != spec:
            raise ValueError("Model map changed since the reviewed plan; preview again")

        return cls(
            root=root,
            report_path=report_path,
            report_bytes=report_read.content,
            report_sha256=digest_bytes(report_read.content),
            report=report,
            metadata_path=metadata_path,
            metadata_bytes=metadata_read.content,
            metadata_sha256=digest_bytes(metadata_read.content),
            metadata=metadata,
            map_path=map_path,
            map_bytes=map_read.content,
            map_sha256=digest_bytes(map_read.content),
            model_map=model_map,
        )

    def require_current(self) -> None:
        """Reject any report, commit-marker, or locked-map change after capture."""
        for path, expected, label in (
            (self.report_path, self.report_bytes, "PLAN report"),
            (self.metadata_path, self.metadata_bytes, "PLAN commit marker"),
            (self.map_path, self.map_bytes, "locked model map"),
        ):
            try:
                current = read_regular_bytes(path).content
            except (OSError, ValueError) as exc:
                raise ValueError(
                    f"Reviewed model-population {label} is unavailable: {exc}"
                ) from exc
            if current != expected:
                raise ValueError(f"Reviewed model-population {label} changed during apply")


def _owned_path(root: Path, path: Path) -> Path:
    candidate = path if path.is_absolute() else root / path
    try:
        relative = candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("Model-population receipt is outside this repository") from exc
    return repo_path(root, relative.as_posix())
