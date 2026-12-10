"""Build exact, reviewable source edits for a captured 3D model-map input set."""

from __future__ import annotations

import difflib
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from .contracts import (
    read_model,
    repo_path,
    repo_path_is_within,
    update_project_manifest_inputs,
)
from .discovery import ProjectRegistrySnapshot
from .kicad_sexpr import sexpr_atoms as _atoms
from .kicad_sexpr import sexpr_children as _children
from .layout import layout
from .library_catalog_models import LibrariesCatalog
from .model_population_inputs import (
    ModelPopulationInputs,
    capture_model_population_assets,
)
from .model_population_receipt import ModelPopulationReviewReceipt
from .model_population_sources import ModelSourceResolution, resolve_model_source_path
from .model_primitives import Digest, RepositoryPath
from .project_models import ProjectKind, ProjectManifest, ProjectRegistry
from .three_d_models import ModelMap, ModelMapAssignment, ModelPopulationReport


@dataclass(frozen=True, slots=True)
class ModelPopulationManifestAdditions:
    """Project-local and shared model inputs planned for one manifest edit."""

    required_inputs: frozenset[RepositoryPath]
    shared_inputs: frozenset[RepositoryPath]


@dataclass(frozen=True, slots=True)
class ModelPopulationPlan:
    """Typed source and edit bundle consumed by preview and apply adapters."""

    inputs: ModelPopulationInputs
    spec: ModelMap
    board_name: RepositoryPath
    manifest_name: RepositoryPath
    board_path: Path
    manifest_path: Path
    board_before: bytes
    manifest_before: bytes
    board_after: bytes
    manifest_after: bytes
    board_sha256: Digest
    manifest_sha256: Digest
    model_sha256: Mapping[RepositoryPath, Digest]
    locked_assignments: tuple[ModelMapAssignment, ...]
    shared_input_additions: frozenset[RepositoryPath]
    board_diff: str
    manifest_diff: str
    review_receipt: ModelPopulationReviewReceipt | None = None

    def __post_init__(self) -> None:
        if self.inputs.board.content != self.board_before:
            raise ValueError("Model-population plan board bytes differ from its input capture")
        if self.inputs.manifest.content != self.manifest_before:
            raise ValueError("Model-population plan manifest bytes differ from its input capture")
        if self.inputs.board.sha256 != self.board_sha256:
            raise ValueError("Model-population plan board digest differs from its input capture")
        if self.inputs.manifest.sha256 != self.manifest_sha256:
            raise ValueError("Model-population plan manifest digest differs from its input capture")
        if len(self.locked_assignments) != len(self.spec.assignments):
            raise ValueError("Model-population plan must lock every map assignment")


def _diff(before: str, after: str, name: str) -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=f"a/{name}",
            tofile=f"b/{name}",
        )
    )


def validate_shared_model_roots(
    root: Path,
    registry: ProjectRegistry,
    manifest: ProjectManifest,
    catalog: LibrariesCatalog | None = None,
) -> None:
    """Accept shared model roots only through this project's registered libraries."""
    if catalog is None:
        catalog = read_model(repo_path(root, registry.catalogs.libraries), LibrariesCatalog)
    libraries = {item.id: item for item in catalog.libraries}
    if len(libraries) != len(catalog.libraries):
        raise ValueError("Library catalog has duplicate IDs")
    if len(set(manifest.library_ids)) != len(manifest.library_ids):
        raise ValueError("Project has duplicate library_ids")
    missing = sorted(set(manifest.library_ids) - set(libraries))
    if missing:
        raise ValueError(f"Project names unregistered shared libraries: {missing}")
    expected = {libraries[identifier].path for identifier in manifest.library_ids}
    if set(manifest.shared_source_roots) != expected:
        raise ValueError(
            "Project shared_source_roots must match its registered library_ids catalog paths"
        )
    for name in expected:
        if Path(name).parent.as_posix() not in layout(root).library_roots:
            raise ValueError(f"Shared model root is not a registered library island: {name}")
        repo_path(root, name)


def require_shared_consumer_inventory(
    root: Path,
    registry: ProjectRegistry,
    selected_config: str,
    manifest: ProjectManifest,
    models: AbstractSet[str],
    *,
    catalog: LibrariesCatalog | None = None,
    registry_snapshot: ProjectRegistrySnapshot | None = None,
) -> None:
    """Do not introduce a shared asset that another consumer has not inventoried."""
    if not models:
        return
    if catalog is None:
        catalog = read_model(repo_path(root, registry.catalogs.libraries), LibrariesCatalog)
    library_ids_by_root: dict[str, set[str]] = {}
    for library in catalog.libraries:
        library_ids_by_root.setdefault(library.path, set()).add(library.id)
    model_roots: dict[str, str] = {}
    for model in models:
        matches = [
            source for source in manifest.shared_source_roots if repo_path_is_within(model, source)
        ]
        if len(matches) != 1:
            raise ValueError(f"Shared model has no unique registered library root: {model}")
        model_roots[model] = matches[0]
    if registry_snapshot is None:
        consumers = tuple(
            (consumer.config, read_model(repo_path(root, consumer.config), ProjectManifest))
            for consumer in registry.projects
        )
    else:
        consumers = tuple(
            (entry.record.config, entry.manifest) for entry in registry_snapshot.entries
        )
    missing: list[tuple[str, str]] = []
    for consumer_config, consumer_manifest in consumers:
        if consumer_config == selected_config:
            continue
        for model, library_root in model_roots.items():
            consumes_root = library_root in consumer_manifest.shared_source_roots
            consumes_id = bool(
                library_ids_by_root[library_root].intersection(consumer_manifest.library_ids)
            )
            if (consumes_root or consumes_id) and model not in consumer_manifest.shared_inputs:
                missing.append((consumer_config, model))
    if missing:
        repairs = "\n".join(
            f"  {config}: add {model} to shared_inputs" for config, model in sorted(missing)
        )
        raise ValueError(
            "Shared model is not inventoried by every consumer of its registered library. "
            "Update these manifests, then regenerate the model-map plan:\n" + repairs
        )


def _validate_model_map(
    root: Path,
    inputs: ModelPopulationInputs,
    spec: ModelMap,
    project_id: str,
    *,
    apply: bool,
    reviewed_plan: ModelPopulationReport | None,
) -> tuple[ModelPopulationReport | None, ModelPopulationReviewReceipt | None]:
    if spec.project_id != project_id:
        raise ValueError(
            f"Map project {spec.project_id!r} differs from selected project {project_id!r}"
        )
    references = tuple(item.reference for item in spec.assignments)
    if len(references) != len(set(references)):
        raise ValueError("Map has duplicate footprint references")
    if apply and any(item.model_sha256 is None for item in spec.assignments):
        raise ValueError(
            "Apply requires a digest-locked map from a successful dry-run plan; "
            "review its board.diff and manifest.diff first"
        )
    if not apply:
        if reviewed_plan is not None:
            raise ValueError("A reviewed PLAN receipt is valid only for apply")
        return None, None
    receipt = ModelPopulationReviewReceipt.capture(
        root,
        project_id,
        spec,
        map_path=inputs.map_source.path if inputs.map_source is not None else None,
        reviewed_plan=reviewed_plan,
    )
    return receipt.report, receipt


def _resolve_assignments(
    root: Path,
    inputs: ModelPopulationInputs,
    spec: ModelMap,
    manifest: ProjectManifest,
    manifest_path: Path,
    board_path: Path,
) -> tuple[
    ModelPopulationInputs,
    dict[str, str],
    ModelPopulationManifestAdditions,
    Mapping[RepositoryPath, Digest],
    tuple[ModelMapAssignment, ...],
]:
    references: dict[str, str] = {}
    required_inputs: set[RepositoryPath] = set()
    shared_inputs: set[RepositoryPath] = set()
    resolutions: list[ModelSourceResolution] = []
    for item in spec.assignments:
        if not item.model:
            raise ValueError(
                f"{item.reference}: choose a reviewed model path or remove this "
                "unneeded assignment from the draft map"
            )
        resolution = resolve_model_source_path(
            root,
            manifest_path.parent,
            board_path.parent,
            manifest,
            item.model,
        )
        resolutions.append(resolution)
        if resolution.manifest_field == "required_inputs":
            required_inputs.add(resolution.manifest_input_path)
        else:
            shared_inputs.add(resolution.manifest_input_path)
        references[item.reference] = resolution.kicad_reference

    captured = capture_model_population_assets(inputs, tuple(resolutions))
    model_hashes: dict[RepositoryPath, Digest] = {}
    locked_assignments: list[ModelMapAssignment] = []
    for item, resolution in zip(spec.assignments, resolutions, strict=True):
        digest = captured.asset(resolution.manifest_input_path).sha256
        if item.model_sha256 is not None and item.model_sha256 != digest:
            raise ValueError(
                f"{item.reference}: model source changed since review: {item.model}; "
                "create a fresh plan and inspect its diff"
            )
        model_hashes[item.model] = digest
        locked_assignments.append(item.model_copy(update={"model_sha256": digest}))

    additions = ModelPopulationManifestAdditions(
        required_inputs=frozenset(required_inputs),
        shared_inputs=frozenset(shared_inputs),
    )
    return (
        captured,
        references,
        additions,
        MappingProxyType(model_hashes),
        tuple(locked_assignments),
    )


def prepare_model_population_plan(
    root: Path,
    project_id: str,
    inputs: ModelPopulationInputs,
    spec: ModelMap,
    *,
    apply: bool,
    reviewed_plan: ModelPopulationReport | None = None,
) -> ModelPopulationPlan:
    """Validate one captured map and compile its exact board and manifest edits."""
    reviewed_plan, review_receipt = _validate_model_map(
        root,
        inputs,
        spec,
        project_id,
        apply=apply,
        reviewed_plan=reviewed_plan,
    )
    registry = inputs.registry
    record = inputs.configuration.entry.record
    if record.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError(f"Project {project_id} has no PCB")

    manifest = inputs.manifest.value
    manifest_name = record.config
    manifest_path = repo_path(root, manifest_name)
    validate_shared_model_roots(
        root,
        registry,
        manifest,
        inputs.library_catalog.value,
    )
    board_name = Path(record.project).with_suffix(".kicad_pcb").as_posix()
    board_path = repo_path(root, board_name)
    board_before = inputs.board.content
    manifest_before = inputs.manifest.content
    board_sha256 = inputs.board.sha256
    manifest_sha256 = inputs.manifest.sha256
    if spec.board_sha256 != board_sha256:
        raise ValueError(
            f"Board changed since map review: expected {spec.board_sha256}, got {board_sha256}"
        )
    if spec.manifest_sha256 != manifest_sha256:
        raise ValueError("Project manifest changed since map review; create and review a fresh map")

    (
        inputs,
        references,
        additions,
        model_sha256,
        locked_assignments,
    ) = _resolve_assignments(root, inputs, spec, manifest, manifest_path, board_path)
    require_shared_consumer_inventory(
        root,
        registry,
        manifest_name,
        manifest,
        additions.shared_inputs,
        catalog=inputs.library_catalog.value,
        registry_snapshot=inputs.configuration.registry,
    )
    before_board_text = board_before.decode("utf-8")
    before_manifest_text = manifest_before.decode("utf-8")
    board_after = _board_edits(before_board_text, spec, references).encode("utf-8")
    manifest_after = update_project_manifest_inputs(
        before_manifest_text,
        {
            "required_inputs": additions.required_inputs,
            "shared_inputs": additions.shared_inputs,
        },
    ).encode("utf-8")
    board_diff = _diff(before_board_text, board_after.decode("utf-8"), board_name)
    manifest_diff = _diff(before_manifest_text, manifest_after.decode("utf-8"), manifest_name)

    if reviewed_plan is not None and (
        reviewed_plan.board != board_name
        or reviewed_plan.manifest != manifest_name
        or reviewed_plan.board_sha256 != board_sha256
        or reviewed_plan.manifest_sha256 != manifest_sha256
        or reviewed_plan.model_sha256 != model_sha256
        or reviewed_plan.board_diff != board_diff
        or reviewed_plan.manifest_diff != manifest_diff
    ):
        raise ValueError("Source or model map changed since the reviewed plan; preview again")
    inputs.require_current(root)
    return ModelPopulationPlan(
        inputs=inputs,
        spec=spec,
        board_name=board_name,
        manifest_name=manifest_name,
        board_path=board_path,
        manifest_path=manifest_path,
        board_before=board_before,
        manifest_before=manifest_before,
        board_after=board_after,
        manifest_after=manifest_after,
        board_sha256=board_sha256,
        manifest_sha256=manifest_sha256,
        model_sha256=model_sha256,
        locked_assignments=locked_assignments,
        shared_input_additions=additions.shared_inputs,
        board_diff=board_diff,
        manifest_diff=manifest_diff,
        review_receipt=review_receipt,
    )


def _board_edits(source: str, assignments: ModelMap, model_references: Mapping[str, str]) -> str:
    roots = _children(source, 0, len(source))
    if len(roots) != 1 or _atoms(source, roots[0])[:1] != ("kicad_pcb",):
        raise ValueError("Expected exactly one kicad_pcb root expression")
    nodes = _children(source, roots[0].start + 1, roots[0].end - 1)
    wanted = {item.reference for item in assignments.assignments}
    found: dict[str, tuple[int, str]] = {}
    for node in nodes:
        header = _atoms(source, node)
        if not header or header[0] not in {"footprint", "module"}:
            continue
        reference = ""
        models = 0
        for child in _children(source, node.start + 1, node.end - 1):
            atoms = _atoms(source, child)
            if len(atoms) > 2 and (
                atoms[:2] == ("property", "Reference")
                or (atoms[:2] == ("fp_text", "reference") and not reference)
            ):
                reference = atoms[2]
            elif atoms and atoms[0] == "model":
                models += 1
        if reference not in wanted:
            continue
        if reference in found:
            raise ValueError(
                f"Duplicate placed footprint reference {reference!r}; cannot assign safely"
            )
        if models:
            raise ValueError(
                f"{reference}: footprint already has a model assignment; edit it in KiCad instead"
            )
        expression = (
            f'(model "{model_references[reference]}" (offset (xyz 0 0 0)) '
            "(scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))"
        )
        close = node.end - 1
        line_start = source.rfind("\n", 0, close) + 1
        before_close = source[line_start:close]
        if before_close.strip():
            opening_line = source.rfind("\n", 0, node.start) + 1
            opening_indent = source[opening_line : node.start]
            if opening_indent.strip():
                opening_indent = ""
            insertion = f"\n{opening_indent}  {expression}\n{opening_indent}"
        else:
            insertion = f"  {expression}\n{before_close}"
        found[reference] = (close, insertion)
    missing = sorted(wanted - set(found))
    if missing:
        raise ValueError(f"No unique placed footprint for reference(s): {', '.join(missing)}")
    updated = source
    for position, insertion in sorted(found.values(), reverse=True):
        updated = updated[:position] + insertion + updated[position:]
    roots = _children(updated, 0, len(updated))
    if len(roots) != 1 or _atoms(updated, roots[0])[:1] != ("kicad_pcb",):
        raise ValueError("The proposed board edit did not retain a kicad_pcb root")
    return updated
