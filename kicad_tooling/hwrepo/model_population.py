"""Explicit, source-preserving assignment of reviewed PCB 3D model files."""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path
from typing import Literal

from .contracts import repo_path
from .diagnostic_journal import DiagnosticJournal
from .model_inventory import inspect_models
from .model_population_inputs import ModelPopulationInputs
from .model_population_plan import (
    ModelPopulationPlan,
    prepare_model_population_plan,
    require_shared_consumer_inventory,
    validate_shared_model_roots,
)
from .model_population_sources import ModelSourceResolution, resolve_model_source_path
from .project_models import ProjectKind
from .three_d_models import (
    ModelMap,
    ModelMapAssignment,
    ModelPopulationReport,
)

# Preserve the original service-module import surface for existing consumers.
__all__ = [
    "ModelMap",
    "ModelMapAssignment",
    "ModelPopulationReport",
    "ModelSourceResolution",
    "init_model_map",
    "populate_models",
    "render_population_text",
    "require_shared_consumer_inventory",
    "resolve_model_source_path",
    "validate_shared_model_roots",
]


def _digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _replace_bytes(path: Path, value: bytes) -> None:
    descriptor, name = tempfile.mkstemp(prefix=f".{path.name}.model-map-", dir=path.parent)
    staged = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(staged, path.stat().st_mode)
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def render_population_text(report: ModelPopulationReport) -> str:
    lines = [
        f"3D model population: {report.status}",
        f"Project: {report.project_id}",
        f"Receipt: {report.run_directory}",
    ]
    if report.board:
        lines.append(f"Board: {report.board}")
    if report.manifest:
        lines.append(f"Manifest: {report.manifest}")
    if report.draft_map:
        lines.append(f"Draft map: {report.draft_map}")
    if report.locked_map:
        lines.append(f"Locked map: {report.locked_map}")
    if report.status == "DRAFT":
        lines.append("Choose reviewed model paths; remove footprints that do not need models.")
    if report.status == "PLAN":
        lines.append("Review board.diff and manifest.diff, then apply the locked map.")
    lines.append(report.review_notice)
    if report.error:
        lines.append(f"Finding: {report.error}")
    if report.receipt_error:
        lines.append(f"Receipt finalization failed: {report.receipt_error}")
        if report.status == "APPLIED":
            lines.append(
                "Source edits were applied; inspect the board and manifest before retrying."
            )
        elif report.status == "PLAN":
            lines.append("This PLAN is not finalized and cannot authorize apply.")
    if not report.receipt_error or report.status == "APPLIED":
        for command in report.next_commands:
            lines.append(f"Next: {command}")
    return "\n".join(lines)


def _finish_population_report(
    journal: DiagnosticJournal,
    report: ModelPopulationReport,
) -> ModelPopulationReport:
    """Return the source result even when the journal cannot commit its receipt."""
    try:
        journal.finish_named(
            "model-population",
            report,
            render_population_text(report),
            report.status,
        )
    except Exception as exc:  # noqa: BLE001 - retain source outcome if receipt commit fails
        receipt_error = f"{type(exc).__name__}: {exc}"
        try:
            journal.event("run", "RECEIPT_ERROR", receipt_error)
        except OSError:
            pass
        return report.model_copy(
            update={
                "receipt_error": receipt_error,
                "next_commands": report.next_commands if report.status == "APPLIED" else (),
            }
        )
    return report


def populate_models(
    root: Path,
    project_id: str,
    map_path: Path | ModelMap,
    *,
    apply: bool = False,
    output: Path | None = None,
    reviewed_plan: ModelPopulationReport | None = None,
) -> ModelPopulationReport:
    """Plan or apply only explicit, hash-bound model references and inventory entries."""
    root = root.resolve()
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", project_id) is None:
        raise ValueError("Project ID must use letters, digits, periods, underscores or hyphens")
    repo_path(root, "build/diagnostics")
    if output is not None:
        output = root / output if not output.is_absolute() else output
        if not output.is_relative_to(root / "build"):
            raise ValueError("3D output must be under this repository's ignored build/")
        output = repo_path(root, output.relative_to(root).as_posix())
    journal = DiagnosticJournal(root, project_id, output, label="model-map")
    board_name: str | None = None
    manifest_name: str | None = None
    board_digest: str | None = None
    manifest_digest: str | None = None
    model_hashes: dict[str, str] = {}
    board_diff = ""
    manifest_diff = ""
    locked_map: str | None = None
    locked_path: Path | None = None
    locked_bytes: bytes | None = None
    inputs: ModelPopulationInputs | None = None
    source_plan: ModelPopulationPlan | None = None
    try:
        with journal.stage("map-and-project"):
            map_input: Path | ModelMap = map_path
            inputs = ModelPopulationInputs.capture(root, project_id, map_input)
            spec = inputs.map_value
            if spec is None:
                raise ValueError("Model map capture did not produce a typed map")
            board_name = inputs.board.board
            manifest_name = inputs.manifest.path
            board_digest = inputs.board.sha256
            manifest_digest = inputs.manifest.sha256
            journal.save_model("model-map", spec)
        with journal.stage("source-plan"):
            source_plan = prepare_model_population_plan(
                root,
                project_id,
                inputs,
                spec,
                apply=apply,
                reviewed_plan=reviewed_plan,
            )
            inputs = source_plan.inputs
            board_name = source_plan.board_name
            manifest_name = source_plan.manifest_name
            board_digest = source_plan.board_sha256
            manifest_digest = source_plan.manifest_sha256
            model_hashes.update(source_plan.model_sha256)
            board_diff = source_plan.board_diff
            manifest_diff = source_plan.manifest_diff
            inputs.require_current(root)
            (journal.directory / "board.diff").write_text(board_diff, encoding="utf-8")
            (journal.directory / "manifest.diff").write_text(manifest_diff, encoding="utf-8")
            if not apply:
                locked_path = journal.directory / "locked-model-map.json"
                locked_spec = source_plan.spec.model_copy(
                    update={"assignments": source_plan.locked_assignments}
                )
                locked_bytes = (locked_spec.model_dump_json(indent=2) + "\n").encode("utf-8")
                locked_path.write_bytes(locked_bytes)
                locked_map = str(locked_path)
                try:
                    inputs.require_current(root)
                except (OSError, ValueError):
                    try:
                        if (
                            not locked_path.is_symlink()
                            and locked_path.read_bytes() == locked_bytes
                        ):
                            locked_path.unlink()
                    except OSError:
                        pass
                    raise
        status: Literal["DRAFT", "PLAN", "APPLIED", "FAIL", "ERROR"] = "PLAN"
        if apply:
            with journal.stage("apply"):
                if source_plan.review_receipt is None:
                    raise ValueError("Apply requires a finalized model-population PLAN receipt")
                source_plan.review_receipt.require_current()
                if _digest(source_plan.board_path.read_bytes()) != board_digest:
                    raise ValueError("Board changed after planning; no edits applied")
                if _digest(source_plan.manifest_path.read_bytes()) != manifest_digest:
                    raise ValueError("Manifest changed after planning; no edits applied")
                for name, digest in model_hashes.items():
                    if _digest(repo_path(root, name).read_bytes()) != digest:
                        raise ValueError(f"Model source changed after planning: {name}")
                require_shared_consumer_inventory(
                    root,
                    inputs.registry,
                    source_plan.manifest_name,
                    inputs.manifest.value,
                    source_plan.shared_input_additions,
                    catalog=inputs.library_catalog.value,
                    registry_snapshot=inputs.configuration.registry,
                )
                try:
                    _replace_bytes(source_plan.board_path, source_plan.board_after)
                    _replace_bytes(source_plan.manifest_path, source_plan.manifest_after)
                    if (
                        source_plan.board_path.read_bytes() != source_plan.board_after
                        or source_plan.manifest_path.read_bytes() != source_plan.manifest_after
                    ):
                        raise ValueError("Source readback differs from the reviewed edit")
                    inputs.require_current(
                        root,
                        expected_board=source_plan.board_after,
                        expected_manifest=source_plan.manifest_after,
                    )
                    source_plan.review_receipt.require_current()
                except (OSError, ValueError):
                    # Restore only our exact bytes; never overwrite a separate editor's update.
                    for path, after, before in (
                        (source_plan.board_path, source_plan.board_after, source_plan.board_before),
                        (
                            source_plan.manifest_path,
                            source_plan.manifest_after,
                            source_plan.manifest_before,
                        ),
                    ):
                        if path.read_bytes() == after:
                            _replace_bytes(path, before)
                    raise
                status = "APPLIED"
        next_commands = (
            (
                f"python -B -m kicad_tooling.verify --project {project_id} --depth native",
                f"python -B -m kicad_tooling.visualize --project {project_id} --check-models",
                f"python -B -m kicad_tooling.visualize --project {project_id}",
            )
            if apply
            else (
                (
                    f"python -B -m kicad_tooling.visualize --project {project_id} --map-models "
                    f"{locked_map} --apply"
                ),
            )
        )
        result = ModelPopulationReport(
            status=status,
            project_id=project_id,
            run_directory=str(journal.directory),
            board=board_name,
            manifest=manifest_name,
            board_sha256=board_digest,
            manifest_sha256=manifest_digest,
            model_sha256=model_hashes,
            locked_map=locked_map,
            board_diff=board_diff,
            manifest_diff=manifest_diff,
            next_commands=next_commands,
        )
    except (OSError, ValueError, UnicodeError) as exc:
        if locked_path is not None and locked_bytes is not None:
            try:
                if not locked_path.is_symlink() and locked_path.read_bytes() == locked_bytes:
                    locked_path.unlink()
            except OSError:
                pass
        result = ModelPopulationReport(
            status="FAIL",
            project_id=project_id,
            run_directory=str(journal.directory),
            board=board_name,
            manifest=manifest_name,
            board_sha256=board_digest,
            manifest_sha256=manifest_digest,
            model_sha256=model_hashes,
            board_diff=board_diff,
            manifest_diff=manifest_diff,
            error=str(exc),
        )
    except Exception as exc:  # noqa: BLE001 - retain a tooling-fault receipt for agent diagnosis
        try:
            journal.fail(exc)
        except OSError as journal_exc:
            journal_error = f"{type(journal_exc).__name__}: {journal_exc}"
        else:
            journal_error = None
        result = ModelPopulationReport(
            status="ERROR",
            project_id=project_id,
            run_directory=str(journal.directory),
            board=board_name,
            manifest=manifest_name,
            board_sha256=board_digest,
            manifest_sha256=manifest_digest,
            model_sha256=model_hashes,
            board_diff=board_diff,
            manifest_diff=manifest_diff,
            error=str(exc),
            receipt_error=journal_error,
        )
    return _finish_population_report(journal, result)


def init_model_map(
    root: Path, project_id: str, destination: Path, *, output: Path | None = None
) -> ModelPopulationReport:
    """Write an ignored, unapproved map draft with hashes and candidate hints."""
    root = root.resolve()
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", project_id) is None:
        raise ValueError("Project ID must use letters, digits, periods, underscores or hyphens")
    destination = root / destination if not destination.is_absolute() else destination
    if not destination.is_relative_to(root / "build") or destination.suffix != ".json":
        raise ValueError(
            "Draft model map must be a JSON file under this repository's ignored build/"
        )
    destination = repo_path(root, destination.relative_to(root).as_posix())
    repo_path(root, "build/diagnostics")
    if output is not None:
        output = root / output if not output.is_absolute() else output
        if not output.is_relative_to(root / "build"):
            raise ValueError("3D output must be under this repository's ignored build/")
        output = repo_path(root, output.relative_to(root).as_posix())
    journal = DiagnosticJournal(root, project_id, output, label="model-map")
    board_name: str | None = None
    manifest_name: str | None = None
    board_digest: str | None = None
    manifest_digest: str | None = None
    draft_bytes: bytes | None = None
    published_draft: Path | None = None
    inputs: ModelPopulationInputs | None = None
    try:
        with journal.stage("draft-map"):
            reserved_receipts = {
                "run.json",
                "events.log",
                "error.txt",
                "model-population.json",
                "model-population.txt",
                "board.diff",
                "manifest.diff",
                "locked-model-map.json",
            }
            if destination.parent == journal.directory and destination.name in reserved_receipts:
                raise ValueError(f"Draft map path collides with receipt file: {destination.name}")
            inputs = ModelPopulationInputs.capture(root, project_id)
            record = inputs.configuration.entry.record
            if record.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
                raise ValueError(f"Select a registered PCB or PCB-only project: {project_id}")
            manifest_name = record.config
            board_name = Path(record.project).with_suffix(".kicad_pcb").as_posix()
            board_digest = inputs.board.sha256
            manifest_digest = inputs.manifest.sha256
            inventory = inspect_models(
                root,
                inputs.configuration.config_document.value,
                source=inputs.board,
            )
            unassigned = tuple(item for item in inventory.footprints if not item.models)
            if not unassigned:
                raise ValueError("This board has no unassigned footprints to draft")
            refs = [item.reference for item in unassigned]
            if len(refs) != len(set(refs)) or any(ref.startswith("<unknown") for ref in refs):
                raise ValueError("Board has duplicate or unreadable references; repair it in KiCad")
            payload = ModelMap(
                project_id=project_id,
                board_sha256=board_digest,
                manifest_sha256=manifest_digest,
                assignments=tuple(
                    ModelMapAssignment(
                        reference=item.reference,
                        model="",
                        candidate_assets=item.candidate_assets,
                    )
                    for item in unassigned
                ),
            )
            inputs.require_current(root)
            destination.parent.mkdir(parents=True, exist_ok=True)
            draft_bytes = (payload.model_dump_json(indent=2, exclude_none=True) + "\n").encode(
                "utf-8"
            )
            descriptor, name = tempfile.mkstemp(prefix=".draft-model-map-", dir=destination.parent)
            staged = Path(name)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(draft_bytes)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.link(staged, destination)
                published_draft = destination
            finally:
                staged.unlink(missing_ok=True)
            try:
                inputs.require_current(root)
            except (OSError, ValueError):
                try:
                    if not destination.is_symlink() and destination.read_bytes() == draft_bytes:
                        destination.unlink()
                except OSError:
                    pass
                published_draft = None
                raise
            journal.event("draft-map", "SAVED", str(destination))
        result = ModelPopulationReport(
            status="DRAFT",
            project_id=project_id,
            run_directory=str(journal.directory),
            board=board_name,
            manifest=manifest_name,
            board_sha256=board_digest,
            manifest_sha256=manifest_digest,
            draft_map=str(destination),
            next_commands=(
                "Choose exact reviewed model files for desired references in the draft map.",
                f"python -B -m kicad_tooling.visualize --project {project_id} --map-models {destination}",
            ),
        )
    except (OSError, ValueError, UnicodeError) as exc:
        if published_draft is not None and draft_bytes is not None:
            try:
                if not published_draft.is_symlink() and published_draft.read_bytes() == draft_bytes:
                    published_draft.unlink()
            except OSError:
                pass
        result = ModelPopulationReport(
            status="FAIL",
            project_id=project_id,
            run_directory=str(journal.directory),
            board=board_name,
            manifest=manifest_name,
            board_sha256=board_digest,
            manifest_sha256=manifest_digest,
            error=str(exc),
        )
    except Exception as exc:  # noqa: BLE001 - retain a tooling-fault receipt for agent diagnosis
        try:
            journal.fail(exc)
        except OSError as journal_exc:
            journal_error = f"{type(journal_exc).__name__}: {journal_exc}"
        else:
            journal_error = None
        result = ModelPopulationReport(
            status="ERROR",
            project_id=project_id,
            run_directory=str(journal.directory),
            board=board_name,
            manifest=manifest_name,
            board_sha256=board_digest,
            manifest_sha256=manifest_digest,
            error=str(exc),
            receipt_error=journal_error,
        )
    return _finish_population_report(journal, result)
