"""Choose reviewed catalog parts, preview source edits, then apply a locked plan."""

from __future__ import annotations

import difflib
import hashlib
import os
import shlex
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from .contract_coach import NetlistRunner, capture, inspect_summary
from .contracts import read_model, repo_path, update_project_manifest_parts
from .electrical_project_context import resolve_electrical_project_context
from .evidence import digest
from .model_population import require_shared_consumer_inventory
from .part_cad import preview_cad, read_cad_components
from .part_catalog_models import PartRecord, PartsCatalog
from .part_selection_guidance import part_selection_contract_guidance
from .part_selection_models import (
    PartCadComponent,
    PartPickerItem,
    PartPickerReport,
    PartSelectionMap,
    PartSelectionReport,
    PartSourceEdit,
)
from .part_selection_publication import (
    publish_blocked_selection_report,
    staged_part_selection_receipt,
)
from .part_selection_sources import (
    PartCadSourceSnapshot,
    capture_part_cad_source_snapshot,
    part_candidate_problem,
    read_parts_catalog,
    require_part_cad_preconditions_current,
    resolve_part_cad_model,
)
from .parts_workflow import local_path, preferences_path
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .purchasing import read_components
from .purchasing_models import PurchasingComponent
from .purchasing_preference_models import PurchasingPreferences
from .source_state_models import SourcePreconditionInventory


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _text(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def _receipt(root: Path, output: Path) -> Path:
    output = local_path(root, output)
    if (
        not output.is_relative_to(root / "build")
        or output == root / "build"
        or not output.is_dir()
        or any(output.iterdir())
    ):
        raise ValueError("Part picker requires a new empty receipt directory below ignored build/")
    return output


def _verify_snapshot(
    root: Path,
    project_id: str,
    expected: SourcePreconditionInventory,
    project_configuration_sources: ProjectConfigurationSources | None = None,
) -> None:
    """Adapt the persisted map shape to the source owner's typed freshness check."""
    require_part_cad_preconditions_current(
        root,
        project_id,
        expected,
        project_configuration_sources,
    )


def picker_choices(
    root: Path,
    project_id: str,
    components: tuple[PartCadComponent, ...],
    catalog: PartsCatalog,
    project_configuration_sources: ProjectConfigurationSources,
) -> tuple[tuple[PartPickerItem, ...], tuple[PartRecord, ...]]:
    items: list[PartPickerItem] = []
    accepted: dict[str, PartRecord] = {}
    for component in components:
        choices: list[str] = []
        issues: list[str] = []
        if component.dnp or component.exclude_from_bom:
            issues.append("Excluded from this assembly's purchasing; keep the recorded exclusion.")
        else:
            for part in sorted(catalog.parts, key=lambda item: item.id):
                if part.cad is None or (part.cad.symbol_id, part.cad.value) != (
                    component.symbol_id,
                    component.value,
                ):
                    continue
                problem = part_candidate_problem(part)
                if problem is not None:
                    issues.append(f"{part.id}: {problem}")
                    continue
                try:
                    model_reference = resolve_part_cad_model(
                        root,
                        project_id,
                        part,
                        project_configuration_sources,
                    ).kicad_reference
                    preview_cad(
                        root,
                        project_id,
                        {component.reference: part},
                        {component.reference: model_reference},
                        project_configuration_sources=project_configuration_sources,
                    )
                except ValueError as error:
                    issues.append(f"{part.id}: {error}")
                    continue
                choices.append(part.id)
                accepted[part.id] = part
            if not choices:
                issues.append(
                    "Add an approved real catalog part with a reviewed CAD binding for "
                    f"symbol {component.symbol_id!r} and exact value {component.value!r}; "
                    "include its model source in the project's declared inputs."
                )
        items.append(
            PartPickerItem(component=component, choice_ids=tuple(choices), issues=tuple(issues))
        )
    return tuple(items), tuple(accepted[identifier] for identifier in sorted(accepted))


def component_inventories_match(
    components: tuple[PartCadComponent, ...],
    native: tuple[PurchasingComponent, ...],
) -> bool:
    """Compare the editable and native identity fields used by the picker."""
    actual: dict[str, tuple[str, str, str | None, bool, bool]] = {
        component.reference: (
            component.value,
            component.footprint,
            component.part_id,
            component.dnp,
            component.exclude_from_bom,
        )
        for component in components
    }
    observed: dict[str, tuple[str, str, str | None, bool, bool]] = {
        component.reference: (
            component.value,
            component.footprint,
            component.part_id,
            component.dnp,
            component.exclude_from_bom,
        )
        for component in native
    }
    return actual == observed


def create_picker(
    root: Path,
    project_id: str,
    output: Path,
    runner: NetlistRunner,
    native_summary: Path | None = None,
    *,
    source_snapshot: PartCadSourceSnapshot | None = None,
) -> PartPickerReport:
    root = root.resolve()
    evidence = None
    try:
        output = _receipt(root, output)
        source_snapshot = source_snapshot or capture_part_cad_source_snapshot(root, project_id)
        before = source_snapshot.preconditions
        configuration_sources = source_snapshot.project_configuration_sources or (
            capture_project_configuration_by_id(root, project_id)
        )
        if native_summary is None:
            evidence = capture(
                root,
                project_id,
                output,
                runner,
                project_configuration_sources=configuration_sources,
            )
            netlist = output / "netlist.xml"
        else:
            summary = native_summary if native_summary.is_absolute() else root / native_summary
            evidence = inspect_summary(
                root,
                project_id,
                summary,
                project_configuration_sources=configuration_sources,
            )
            netlist = (summary if summary.is_dir() else summary.parent) / "netlist.xml"
        if evidence.status != "READY_FOR_REVIEW":
            raise ValueError(
                "; ".join(evidence.issues) + ". Declare reviewed model assets in "
                "required_inputs/shared_inputs before opening the picker."
            )
        if digest(netlist) != evidence.netlist_sha256:
            raise ValueError("Native netlist changed after verification; capture a fresh picker")
        components = read_cad_components(
            root,
            project_id,
            project_configuration_sources=configuration_sources,
        )
        native = read_components(netlist)
        if not component_inventories_match(components, native):
            raise ValueError(
                "Native component inventory differs from the editable schematic; "
                "save the current assembly and recapture before selecting"
            )
        items, choices = picker_choices(
            root,
            project_id,
            components,
            read_parts_catalog(root, configuration_sources),
            configuration_sources,
        )
        _verify_snapshot(root, project_id, before, configuration_sources)
        if digest(netlist) != evidence.netlist_sha256:
            raise ValueError("Native netlist changed during picker generation")
        if native_summary is not None:
            (output / "netlist.xml").write_bytes(netlist.read_bytes())
            if digest(output / "netlist.xml") != evidence.netlist_sha256:
                raise ValueError("Native netlist changed while saving picker evidence")
        draft = PartSelectionMap(project_id=project_id, preconditions=before)
        (output / "selection-draft.json").write_text(
            draft.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        return PartPickerReport(
            status="READY" if choices else "NEEDS_CATALOG",
            project_id=project_id,
            items=items,
            choices=choices,
            selection_template=draft,
            receipt_dir=str(output),
            evidence=evidence,
        )
    except (OSError, ValueError, TypeError) as error:
        return PartPickerReport(
            status="BLOCKED",
            project_id=project_id,
            receipt_dir=str(output),
            evidence=evidence,
            issues=(str(error),),
        )


def _planned_edits(
    root: Path,
    project_id: str,
    spec: PartSelectionMap,
    project_configuration_sources: ProjectConfigurationSources,
) -> tuple[tuple[PartSourceEdit, ...], tuple[str, ...]]:
    if not spec.assignments:
        raise ValueError(
            "Choose at least one compatible catalog part in the picker before previewing"
        )
    resolve_electrical_project_context(
        root,
        project_id,
        project_config_document=project_configuration_sources.config_document,
    )  # Never bypass declared native-source inventory with an edited map.
    catalog = read_parts_catalog(root, project_configuration_sources)
    records = {part.id: part for part in catalog.parts}
    components = {
        component.reference: component
        for component in read_cad_components(
            root,
            project_id,
            project_configuration_sources=project_configuration_sources,
        )
    }
    selected: dict[str, PartRecord] = {}
    model_references: dict[str, str] = {}
    additions: dict[str, set[str]] = {"required_inputs": set(), "shared_inputs": set()}
    project = project_configuration_sources.project
    manifest_path = repo_path(root, project.config)
    manifest = project_configuration_sources.entry.manifest
    for assignment in spec.assignments:
        component = components.get(assignment.reference)
        part = records.get(assignment.part_id)
        if component is None or component.dnp or component.exclude_from_bom:
            raise ValueError(
                f"{assignment.reference}: selection is not a fitted schematic component"
            )
        if part is None:
            raise ValueError(f"{assignment.reference}: unknown catalog part {assignment.part_id}")
        problem = part_candidate_problem(part)
        if problem is not None:
            raise ValueError(f"{assignment.part_id}: {problem}")
        if part.cad is None or (part.cad.symbol_id, part.cad.value) != (
            component.symbol_id,
            component.value,
        ):
            raise ValueError(
                f"{assignment.reference}: selected part must preserve the exact symbol and electrical value"
            )
        resolution = resolve_part_cad_model(
            root,
            project_id,
            part,
            project_configuration_sources,
        )
        additions[resolution.manifest_field].add(resolution.manifest_input_path)
        model_references[assignment.reference] = resolution.kicad_reference
        selected[assignment.reference] = part
    require_shared_consumer_inventory(
        root,
        project_configuration_sources.registry.registry,
        project.config,
        manifest,
        additions["shared_inputs"],
    )
    changes = preview_cad(
        root,
        project_id,
        selected,
        model_references,
        project_configuration_sources=project_configuration_sources,
    )
    if changes.issues:
        raise ValueError("; ".join(changes.issues))
    edits = list(changes.edits)
    replaced_ids = {
        components[reference].part_id
        for reference, part in selected.items()
        if components[reference].part_id is not None and components[reference].part_id != part.id
    }
    remaining_ids = {
        selected[reference].id if reference in selected else component.part_id
        for reference, component in components.items()
    }
    retired_ids = tuple(
        sorted(identifier for identifier in replaced_ids - remaining_ids if identifier is not None)
    )
    manifest_before = _text(manifest_path)
    manifest_after = update_project_manifest_parts(
        manifest_before, tuple(part.id for part in selected.values()), additions, retired_ids
    )
    if manifest_before != manifest_after:
        edits.append(
            PartSourceEdit(path=project.config, before=manifest_before, after=manifest_after)
        )
    prefs_path = preferences_path(root, project_id, None)
    prefs_before = _text(prefs_path) if prefs_path.exists() else None
    prefs = (
        read_model(prefs_path, PurchasingPreferences)
        if prefs_before is not None
        else PurchasingPreferences()
    )
    overrides = {
        identifier: sku
        for identifier, sku in prefs.digikey_skus.items()
        if identifier not in retired_ids
    }
    for part in selected.values():
        if part.cad is not None and part.cad.digikey_sku is not None:
            existing = overrides.get(part.id)
            if existing is not None and existing != part.cad.digikey_sku:
                raise ValueError(
                    f"{part.id}: saved DigiKey SKU conflicts with the reviewed CAD catalog binding; review both records"
                )
            overrides[part.id] = part.cad.digikey_sku
    prefs_after = (
        PurchasingPreferences(
            boards=prefs.boards,
            spare_percent=prefs.spare_percent,
            spare_minimum=prefs.spare_minimum,
            digikey_skus=overrides,
        ).model_dump_json(indent=2)
        + "\n"
    )
    if prefs_before != prefs_after:
        edits.append(
            PartSourceEdit(
                path=prefs_path.relative_to(root).as_posix(), before=prefs_before, after=prefs_after
            )
        )
    paths = [edit.path for edit in edits]
    if len(paths) != len(set(paths)):
        raise ValueError("Selection generated conflicting edits for one source file")
    for edit in edits:
        path = repo_path(root, edit.path)
        current = _text(path) if path.is_file() else None
        if current != edit.before:
            raise ValueError(f"{edit.path}: source changed during preview")
    return tuple(sorted(edits, key=lambda edit: edit.path)), changes.pending_references


def _apply_edits(
    root: Path,
    project_id: str,
    edits: tuple[PartSourceEdit, ...],
    preconditions: SourcePreconditionInventory,
    publish_receipt: Callable[[], None],
) -> None:
    """Stage source bytes and the receipt, rolling back if either commit fails."""
    applied: list[PartSourceEdit] = []
    expected = dict(preconditions)
    with tempfile.TemporaryDirectory(prefix=".part-selection-", dir=root / "build") as temporary:
        directory = Path(temporary)
        for index, edit in enumerate(edits):
            staged = directory / str(index)
            staged.write_bytes(edit.after.encode("utf-8"))
            path = repo_path(root, edit.path)
            if path.exists():
                os.chmod(staged, path.stat().st_mode)
        try:
            for index, edit in enumerate(edits):
                _verify_snapshot(root, project_id, expected)
                path = repo_path(root, edit.path)
                path.parent.mkdir(parents=True, exist_ok=True)
                os.replace(directory / str(index), path)
                applied.append(edit)
                expected[edit.path] = _sha(edit.after)
            _verify_snapshot(root, project_id, expected)
            publish_receipt()
        except (OSError, ValueError) as error:
            rollback_errors: list[str] = []
            for index, edit in enumerate(reversed(applied)):
                path = repo_path(root, edit.path)
                try:
                    if not path.is_file() or digest(path) != _sha(edit.after):
                        raise ValueError(
                            f"{edit.path}: changed externally; retained for manual recovery"
                        )
                    if edit.before is None:
                        path.unlink()
                    else:
                        restored = directory / f"rollback-{index}"
                        restored.write_bytes(edit.before.encode("utf-8"))
                        os.chmod(restored, path.stat().st_mode)
                        os.replace(restored, path)
                except (OSError, ValueError) as rollback_error:
                    rollback_errors.append(str(rollback_error))
            if rollback_errors:
                raise ValueError(
                    f"Selection failed: {error}. Rollback needs review: "
                    + "; ".join(rollback_errors)
                ) from error
            raise


def selection(
    root: Path,
    project_id: str,
    map_path: Path,
    output: Path,
    apply: bool = False,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
) -> PartSelectionReport:
    root = root.resolve()
    edits: tuple[PartSourceEdit, ...] = ()
    pending: tuple[str, ...] = ()
    try:
        with staged_part_selection_receipt(root, output) as publication:
            output = publication.output_directory
            map_path = map_path if map_path.is_absolute() else root / map_path
            spec = read_model(map_path, PartSelectionMap)
            if spec.project_id != project_id:
                raise ValueError("Selection map belongs to a different project")
            if apply and not spec.locked:
                raise ValueError("Apply requires the locked map from a successful source preview")
            configuration_sources = (
                project_configuration_sources
                or capture_project_configuration_by_id(root, project_id)
            )
            if configuration_sources.project.id != project_id:
                raise ValueError("Selection configuration belongs to another project")
            _verify_snapshot(root, project_id, spec.preconditions, configuration_sources)
            edits, pending = _planned_edits(root, project_id, spec, configuration_sources)
            contract_guidance = part_selection_contract_guidance(
                root,
                project_id,
                spec,
                configuration_sources,
            )
            after_hashes = {edit.path: _sha(edit.after) for edit in edits}
            if spec.locked and dict(spec.after_hashes) != after_hashes:
                raise ValueError(
                    "Locked selection differs from recalculated edits; preview a fresh draft"
                )
            if not spec.locked and spec.after_hashes:
                raise ValueError("A draft selection cannot supply locked after hashes")
            _verify_snapshot(root, project_id, spec.preconditions, configuration_sources)
            diffs = "".join(
                "".join(
                    difflib.unified_diff(
                        (edit.before or "").splitlines(keepends=True),
                        edit.after.splitlines(keepends=True),
                        fromfile=f"a/{edit.path}",
                        tofile=f"b/{edit.path}",
                    )
                )
                for edit in edits
            )
            locked = PartSelectionMap(
                project_id=project_id,
                preconditions=spec.preconditions,
                assignments=spec.assignments,
                locked=True,
                after_hashes=after_hashes,
            )
            locked_path = output / "selection-locked.json"
            status: Literal["PLAN", "APPLIED", "APPLIED_NEEDS_PCB_UPDATE", "BLOCKED"] = (
                "APPLIED_NEEDS_PCB_UPDATE" if apply and pending else "APPLIED" if apply else "PLAN"
            )
            commands = (
                (
                    (f"python -B -m kicad_tooling.parts --project {project_id} --sync-models",)
                    if pending
                    else (
                        f"python -B -m kicad_tooling.verify --project {project_id} --depth native",
                        f"python -B -m kicad_tooling.visualize --project {project_id}",
                        f"python -B -m kicad_tooling.parts --project {project_id}",
                    )
                )
                if apply
                else (
                    f"python -B -m kicad_tooling.parts --project {project_id} --selection {shlex.quote(str(locked_path))} --apply",
                )
            )
            issues = (
                (
                    "Update PCB from Schematic (F8) in KiCad, save, then preview --sync-models for: "
                    + ", ".join(pending),
                )
                if pending
                else ()
            ) + contract_guidance
            report = PartSelectionReport(
                status=status,
                project_id=project_id,
                edits=edits,
                pending_references=pending,
                locked_map=str(locked_path),
                next_commands=commands,
                issues=issues,
                receipt_dir=str(output),
            )
            publication.write(report, selection_diff=diffs, locked_map=locked)
            if apply:
                _apply_edits(
                    root,
                    project_id,
                    edits,
                    spec.preconditions,
                    publication.publish,
                )
        return report
    except (OSError, ValueError, TypeError) as error:
        blocked = PartSelectionReport(
            status="BLOCKED",
            project_id=project_id,
            edits=edits,
            pending_references=pending,
            issues=(str(error),),
            receipt_dir=str(output),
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


def resume_selection(root: Path, project_id: str, output: Path) -> PartSelectionReport:
    """Preview CAD model synchronization using only already selected schematic PART_IDs."""
    from .part_picker_resume import resume_selection as resume

    return resume(root, project_id, output)
