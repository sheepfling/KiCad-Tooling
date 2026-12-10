"""Inspect one sourced CAD bundle and install project-local libraries with a locked plan.

Installing library data does not select a purchasing part, approve pin functions, or
change placed symbols, pads, nets, routing, or independent electrical expectations.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import kicad_sexpr as sx
from .cad_bundle_inspection import (
    CadBundleManifestCapture,
    capture_bundle_manifest,
    inspect_bundle,
    inspect_named_symbol,
    validate_bundle,
)
from .cad_bundle_inspection import (
    normalize_native_footprint as _native_footprint,
)
from .cad_bundle_inspection import (
    require_unlinked_bundle_directory as _unlinked_directory,
)
from .cad_source_models import (
    CadBundleCheck,
    CadImportPlan,
    CadImportReport,
)
from .cad_source_transaction import (
    CadSourceEdit,
    apply_cad_source_edits,
    render_cad_source_diff,
    require_empty_cad_receipt,
    staged_cad_receipt,
)
from .content_digest import digest_bytes
from .contracts import (
    read_model,
    repo_path,
    update_project_manifest_inputs,
)
from .discovery import load_config
from .part_selection_sources import (
    capture_part_cad_source_snapshot,
    part_cad_snapshot_from_preconditions,
    require_part_cad_source_snapshot_current,
)
from .parts_workflow import local_path, selected_project
from .project_models import ProjectManifest
from .project_source_hashes import hash_project_sources as hashes

__all__ = ["apply", "inspect_bundle", "plan"]


@dataclass(frozen=True, slots=True)
class CadLibraryImportBuild:
    """Name the validated plan inputs prepared for CAD source publication."""

    check: CadBundleCheck
    edits: tuple[CadSourceEdit, ...]
    symbol_id: str
    footprint_id: str


def _replace_property(source: str, parent: sx.SExprSpan, name: str, value: str) -> str:
    properties = sx.sexpr_properties(source, parent)
    if name not in properties:
        raise ValueError(f"Sourced symbol is missing its {name} property")
    token = sx.sexpr_tokens(source, properties[name])[2]
    return source[: token.start] + sx.quote_sexpr_atom(value) + source[token.end :]


def _table(source: str | None, kind: str, nickname: str, uri: str) -> str:
    entry = (
        f'(lib (name {sx.quote_sexpr_atom(nickname)})(type "KiCad")'
        f'(uri {sx.quote_sexpr_atom(uri)})(options "")(descr "Sourced CAD; review pinout and physical fit"))'
    )
    if source is None:
        return f"({kind}\n  (version 7)\n  {entry}\n)\n"
    parent = sx.sexpr_root(source, kind)
    seen: set[str] = set()
    for node in sx.sexpr_nodes(source, parent, "lib"):
        name = sx.sexpr_scalar(source, node, "name")
        if not name or name.casefold() in seen:
            raise ValueError(
                "Project library table contains duplicate or case-conflicting nicknames"
            )
        seen.add(name.casefold())
        if name.casefold() == nickname.casefold():
            if (
                name == nickname
                and sx.sexpr_scalar(source, node, "type") == "KiCad"
                and sx.sexpr_scalar(source, node, "uri") == uri
                and sx.sexpr_scalar(source, node, "options", default="") == ""
            ):
                return source
            raise ValueError(f"Project library nickname conflicts with sourced CAD: {nickname}")
    newline = "\r\n" if "\r\n" in source else "\n"
    return source[: parent.end - 1] + "  " + entry + newline + source[parent.end - 1 :]


def _build(
    root: Path,
    project_id: str,
    directory: Path,
    capture: CadBundleManifestCapture,
) -> CadLibraryImportBuild:
    bundle = capture.bundle
    validation = validate_bundle(directory, capture)
    check = validation.check
    files = validation.files
    project = selected_project(root, project_id)
    config = load_config(root, project.config)
    if set(hashes(root, config.source_roots)) != set(config.required_inputs):
        raise ValueError("Declare the current project source inventory before importing CAD")
    manifest_path = repo_path(root, project.config)
    manifest = read_model(manifest_path, ProjectManifest)
    project_dir = repo_path(root, project.project).parent
    if not any(
        project_dir.is_relative_to(repo_path(manifest_path.parent, name))
        for name in manifest.source_roots
    ):
        raise ValueError("Project CAD libraries must live under a declared local source root")
    fingerprint = capture.sha256[:16]
    nickname = f"CAD_{bundle.supplier_id}_{fingerprint}"
    destination = project_dir / "cad" / "sourced" / f"easyeda-{bundle.supplier_id}" / fingerprint
    symbol_id = nickname + ":" + bundle.symbol_name
    footprint_id = nickname + ":" + bundle.footprint_name
    symbol = files.content_for(bundle.symbol_file).decode("utf-8")
    parent = inspect_named_symbol(symbol, bundle.symbol_name).root
    symbol = _replace_property(symbol, parent, "Footprint", footprint_id)
    footprint = _native_footprint(
        files.content_for(bundle.footprint_file).decode("utf-8"), bundle.footprint_name
    )
    parent = sx.sexpr_root(footprint, "footprint")
    model = sx.sexpr_nodes(footprint, parent, "model")[0]
    token = sx.sexpr_tokens(footprint, model)[1]
    model_target = destination / bundle.model_file
    portable_model = "${KIPRJMOD}/" + model_target.relative_to(project_dir).as_posix()
    footprint = (
        footprint[: token.start] + sx.quote_sexpr_atom(portable_model) + footprint[token.end :]
    )
    proposed: dict[str, bytes] = {}
    for name, content in (
        (bundle.symbol_file, symbol.encode("utf-8")),
        (bundle.footprint_file, footprint.encode("utf-8")),
        (bundle.model_file, files.content_for(bundle.model_file)),
        ("SOURCE.json", capture.content),
        (
            "NOTICE.txt",
            (
                b"Source provenance is recorded in SOURCE.json. Its file hashes describe "
                b"the original provider bundle. Imported symbol and model paths were "
                b"rewritten for this project; model transforms were preserved.\n"
                b"CAD licensing terms, manufacturer pin functions and physical fit are "
                b"not independently verified by this import. No part approval is granted.\n"
                b"Only the paired WRL is installed. STEP output from easyeda2kicad 1.0.1 "
                b"is not substituted because it may omit the model translation.\n"
            ),
        ),
    ):
        target = destination / name
        relative = target.relative_to(root).as_posix()
        repo_path(root, relative)
        proposed[relative] = content
    # Local table edits expose only these explicitly selected assets in KiCad's chooser.
    for name, kind, target in (
        ("sym-lib-table", "sym_lib_table", destination / bundle.symbol_file),
        ("fp-lib-table", "fp_lib_table", (destination / bundle.footprint_file).parent),
    ):
        path = project_dir / name
        relative = path.relative_to(root).as_posix()
        repo_path(root, relative)
        before = path.read_bytes().decode("utf-8") if path.is_file() else None
        uri = "${KIPRJMOD}/" + target.relative_to(project_dir).as_posix()
        proposed[relative] = _table(before, kind, nickname, uri).encode("utf-8")
    before = manifest_path.read_bytes().decode("utf-8")
    additions: dict[str, set[str]] = {
        "required_inputs": {
            Path(path).relative_to(manifest_path.parent.relative_to(root)).as_posix()
            for path in proposed
        },
        "shared_inputs": set(),
    }
    proposed[project.config] = update_project_manifest_inputs(before, additions).encode("utf-8")
    edits: list[CadSourceEdit] = []
    tables = {project_dir / "sym-lib-table", project_dir / "fp-lib-table", manifest_path}
    for name, content in sorted(proposed.items()):
        path = repo_path(root, name)
        previous = path.read_bytes() if path.is_file() else None
        if previous == content:
            continue
        if previous is not None and path not in tables:
            raise ValueError(f"Imported CAD asset conflicts with existing source: {name}")
        if path.exists() and not path.is_file():
            raise ValueError(f"CAD destination is not a regular file: {name}")
        edits.append(CadSourceEdit(name, previous, content))
    return CadLibraryImportBuild(
        check=check,
        edits=tuple(edits),
        symbol_id=symbol_id,
        footprint_id=footprint_id,
    )


def _run(
    root: Path, project_id: str, bundle_dir: Path | None, output: Path, locked: Path | None
) -> CadImportReport:
    root = root.resolve()
    output = require_empty_cad_receipt(root, output)
    check: CadBundleCheck | None = None
    receipt_artifacts: dict[str, bytes] = {}
    try:
        before = capture_part_cad_source_snapshot(root, project_id)
        spec: CadImportPlan | None = None
        if locked is not None:
            spec = read_model(local_path(root, locked), CadImportPlan)
            if spec.project_id != project_id:
                raise ValueError("CAD import plan belongs to another project")
            require_part_cad_source_snapshot_current(
                root,
                project_id,
                part_cad_snapshot_from_preconditions(project_id, spec.preconditions),
            )
            bundle_dir = Path(spec.bundle_dir)
        if bundle_dir is None:
            raise ValueError("Choose a sourced CAD bundle before previewing import")
        directory = _unlinked_directory(bundle_dir)
        manifest_capture = capture_bundle_manifest(directory)
        if spec is not None and manifest_capture.sha256 != spec.bundle_sha256:
            raise ValueError("CAD bundle source metadata changed after preview")
        build = _build(root, project_id, directory, manifest_capture)
        check = build.check
        require_part_cad_source_snapshot_current(root, project_id, before)
        # Recheck the exact manifest and all declared bytes before publication.
        validate_bundle(directory, manifest_capture)
        after_hashes = {edit.path: digest_bytes(edit.after) for edit in build.edits}
        if spec is not None and dict(spec.after_hashes) != after_hashes:
            raise ValueError("CAD import differs from the reviewed plan; preview a fresh bundle")
        plan_record = CadImportPlan(
            project_id=project_id,
            bundle_dir=str(directory),
            bundle_sha256=manifest_capture.sha256,
            preconditions=before.preconditions,
            after_hashes=after_hashes,
        )
        plan_path = output / "cad-import-plan.json"
        diff = render_cad_source_diff(build.edits)
        report = CadImportReport(
            status="APPLIED" if spec is not None else "PLAN",
            project_id=project_id,
            symbol_id=build.symbol_id,
            footprint_id=build.footprint_id,
            files=tuple(after_hashes),
            issues=check.issues,
            check=check,
            plan_path=str(plan_path),
            receipt_directory=str(output),
            diff=diff,
        )
        receipt_artifacts = {
            "cad-import-plan.json": (plan_record.model_dump_json(indent=2) + "\n").encode("utf-8"),
            "cad-import.diff": diff.encode("utf-8"),
            "cad-import-report.json": (report.model_dump_json(indent=2) + "\n").encode("utf-8"),
        }
        with staged_cad_receipt(root, output) as publication:
            publication.write(receipt_artifacts)
            if spec is None:
                publication.publish()
            else:
                apply_cad_source_edits(
                    root,
                    project_id,
                    spec.preconditions,
                    build.edits,
                    publish_receipt=publication.publish,
                )
    except (OSError, ValueError, UnicodeError) as error:
        report = CadImportReport(
            status="BLOCKED",
            project_id=project_id,
            check=check,
            issues=(str(error),),
            receipt_directory=str(output),
        )
        receipt_artifacts["cad-import-report.json"] = (
            report.model_dump_json(indent=2) + "\n"
        ).encode("utf-8")
        if not output.exists():
            output.mkdir(parents=True)
        with staged_cad_receipt(root, output) as publication:
            publication.write(receipt_artifacts)
            publication.publish()
    return report


def plan(root: Path, project_id: str, bundle_dir: Path, output: Path) -> CadImportReport:
    """Preview one immutable source bundle without editing project files."""
    return _run(root, project_id, bundle_dir, output, None)


def apply(root: Path, project_id: str, plan_path: Path, output: Path) -> CadImportReport:
    """Recheck cached source bytes and apply the reviewed import without network access."""
    return _run(root, project_id, None, output, plan_path)
