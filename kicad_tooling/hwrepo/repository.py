"""Portable CAD dependencies, project discovery, and tracked-state hygiene."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Literal
from urllib.parse import urlsplit

from ..git import run_git_text
from .contracts import lexical_absolute_path, repo_path, repo_path_is_within
from .discovery import load_config, load_registry_snapshot, settings
from .evidence import digest
from .model_primitives import Digest
from .project_configuration_sources import ProjectConfigurationSelection
from .repository_policy_models import RepositoryPolicyReport
from .source_state_models import SourceHashInventory

LOCAL_STATE_NAMES = frozenset(
    {
        ".directory",
        ".ds_store",
        ".lsoverride",
        "desktop.ini",
        "ehthumbs.db",
        "fp-info-cache",
        "thumbs.db",
        ".coverage",
    }
)
LOCAL_STATE_DIRECTORIES = frozenset(
    {
        ".appledouble",
        ".evidence",
        ".fseventsd",
        ".history",
        ".idea",
        ".pytest_cache",
        ".ruff_cache",
        ".rumdl_cache",
        ".spotlight-v100",
        ".trashes",
        ".vscode",
        ".vs",
        ".venv",
        "venv",
        "dist",
        "htmlcov",
        "$recycle.bin",
        "__macosx",
        "__pycache__",
        "build",
        "lost+found",
    }
)
LOCAL_STATE_SUFFIXES = frozenset(
    {
        ".bak",
        ".kicad_prl",
        ".lck",
        ".log",
        ".old",
        ".orig",
        ".pid",
        ".pyc",
        ".rej",
        ".swo",
        ".swp",
        ".temp",
        ".tmp",
    }
)
UNMANAGED_ARTIFACT_SUFFIXES = frozenset(
    {
        ".7z",
        ".aac",
        ".aif",
        ".aiff",
        ".apk",
        ".app",
        ".appx",
        ".avi",
        ".avif",
        ".bmp",
        ".bz2",
        ".bundle",
        ".doc",
        ".docm",
        ".docx",
        ".dot",
        ".dotm",
        ".dotx",
        ".dmg",
        ".deb",
        ".eml",
        ".exe",
        ".flac",
        ".gif",
        ".gz",
        ".heic",
        ".ico",
        ".iso",
        ".jpeg",
        ".jpg",
        ".key",
        ".m4a",
        ".m4v",
        ".mkv",
        ".mov",
        ".mp3",
        ".mp4",
        ".mpeg",
        ".mpg",
        ".msg",
        ".msi",
        ".msix",
        ".numbers",
        ".odg",
        ".odp",
        ".ods",
        ".odt",
        ".ogg",
        ".ogv",
        ".one",
        ".opus",
        ".pages",
        ".pkg",
        ".pot",
        ".potm",
        ".potx",
        ".png",
        ".pps",
        ".ppsm",
        ".ppsx",
        ".ppt",
        ".pptm",
        ".pptx",
        ".psd",
        ".rar",
        ".rpm",
        ".svg",
        ".tar",
        ".tgz",
        ".tif",
        ".tiff",
        ".wav",
        ".webm",
        ".webp",
        ".wmv",
        ".xls",
        ".xlsm",
        ".xlsx",
        ".xlt",
        ".xltm",
        ".xltx",
        ".xz",
        ".zip",
        ".zst",
    }
)


def ephemeral(name: str) -> bool:
    path = PurePosixPath(name)
    return (
        path.suffix.casefold() in LOCAL_STATE_SUFFIXES
        or path.name.casefold() in LOCAL_STATE_NAMES
        or path.name.startswith(("._", ".nfs", "_autosave-", "~"))
        or path.name.startswith(".coverage.")
        or path.name.endswith("-bak")
        or any(
            part.casefold() in LOCAL_STATE_DIRECTORIES
            or part.casefold().endswith("-backups")
            or part.casefold().endswith(".egg-info")
            or part.casefold().startswith(".trash-")
            for part in path.parts
        )
    )


def generated_artifact(name: str) -> bool:
    """Classify output locations and unambiguous native manufacturing exports."""
    path = PurePosixPath(name)
    return (
        bool(path.parts)
        and path.parts[0].casefold() in {"generated", "schemas"}
        and name not in {"generated/README.md", "schemas/README.md"}
    ) or path.suffix.casefold() in {".gbr", ".gbrjob", ".ger", ".drl", ".pos", ".net"}


def checkout_input_hashes(root: Path) -> SourceHashInventory:
    """Inventory non-ephemeral checkout bytes, including untracked inputs."""
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("Repository source root is missing")
    result: dict[str, str] = {}
    entries = 0

    def fail(error: OSError) -> None:
        raise error

    for directory, names, files in os.walk(root, topdown=True, onerror=fail):
        base = Path(directory)
        kept: list[str] = []
        for name in sorted(names):
            path = base / name
            relative = path.relative_to(root).as_posix()
            if name == ".git" or ephemeral(relative):
                continue
            if path.is_symlink():
                raise ValueError(f"Checkout input directory is a symlink: {relative}")
            entries += 1
            if entries > 20000:
                raise ValueError("Checkout input inventory exceeds the 20000-entry limit")
            kept.append(name)
        names[:] = kept
        for name in sorted(files):
            path = base / name
            relative = path.relative_to(root).as_posix()
            if name == ".git" or ephemeral(relative):
                continue
            if path.is_symlink():
                raise ValueError(f"Checkout input file is a symlink: {relative}")
            entries += 1
            if entries > 20000:
                raise ValueError("Checkout input inventory exceeds the 20000-entry limit")
            result[relative] = digest(repo_path(root, relative))
    return result


def checkout_input_inventory_sha256(hashes: SourceHashInventory) -> Digest:
    """Fingerprint an exact path-to-digest inventory with deterministic encoding."""
    encoded = json.dumps(
        sorted(hashes.items()),
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def unmanaged_artifact(name: str) -> bool:
    """Return whether a force-added Office, archive, installer or media file is forbidden."""
    path = PurePosixPath(name)
    # Authored documentation figures are source. CAD exports belong in build/.
    if path.suffix.casefold() in {".png", ".svg", ".jpg", ".jpeg", ".webp", ".gif"} and any(
        pair == ("docs", "assets") for pair in zip(path.parts, path.parts[1:])
    ):
        return False
    return path.suffix.casefold() in UNMANAGED_ARTIFACT_SUFFIXES


@dataclass(frozen=True, slots=True)
class CadReference:
    """One literal CAD path observed in a native source file."""

    kind: Literal["uri", "model"]
    location: str
    value: str


def cad_references(root: Path, file: Path, text: str) -> tuple[CadReference, ...]:
    """Share exact location and value extraction with portable CAD validation."""
    result: list[CadReference] = []
    previous_match = 0
    line = 1
    for match in re.finditer(r'\((uri|model)\s+"([^"\n]*)"', text):
        line += text.count("\n", previous_match, match.start())
        previous_match = match.start()
        result.append(
            CadReference(
                kind="uri" if match.group(1) == "uri" else "model",
                location=f"{file.relative_to(root).as_posix()}:{line}",
                value=match.group(2),
            )
        )
    return tuple(result)


def import_source_roots(copied: Collection[str]) -> frozenset[str]:
    """Expand imported file paths into the declared directory scope for CAD review."""
    roots: set[str] = set()
    for name in copied:
        parent = PurePosixPath(name).parent
        while parent != PurePosixPath("."):
            roots.add(parent.as_posix())
            parent = parent.parent
    return frozenset(roots)


def cad_dependencies(
    root: Path,
    file: Path,
    project_dir: Path,
    major: str,
    inventoried_inputs: frozenset[str],
    source_roots: frozenset[str],
    exposed_inputs: frozenset[str] | None = None,
    source_bytes: bytes | None = None,
) -> list[str]:
    issues: list[str] = []
    text = (
        file.read_text(encoding="utf-8") if source_bytes is None else source_bytes.decode("utf-8")
    )
    embedded = set(
        re.findall(
            r'\(file\s+\(name\s+"([^"\n]+)"\)\s+\(type\s+model\)\s+'
            r'\(data\s+\|[A-Za-z0-9+/=\s]+\|\s*\)\s+\(checksum\s+"[A-Fa-f0-9]+"\)\s*\)',
            text,
        )
    )
    for reference in cad_references(root, file, text):
        value = reference.value
        label = reference.location
        embedded_uri = urlsplit(value)
        if embedded_uri.scheme == "kicad-embed":
            # The containing native file is itself inventoried and hashed. Check
            # record presence here; native KiCad owns decoding the embedded bytes.
            if f"{embedded_uri.netloc}{embedded_uri.path}" not in embedded:
                issues.append(f"CAD_PATH: {label}: missing embedded model {value!r}")
            continue
        if "\\" in value or PurePosixPath(value).is_absolute() or PureWindowsPath(value).drive:
            issues.append(f"CAD_PATH: {label}: machine-local dependency {value!r}")
            continue
        allowed = {
            f"KICAD{major}_SYMBOL_DIR",
            f"KICAD{major}_FOOTPRINT_DIR",
            f"KICAD{major}_3DMODEL_DIR",
        }
        variables = re.findall(r"\$\{([^}]+)\}", value)
        if variables and variables[0] in allowed and len(variables) == 1:
            if not repo_path_is_within(value, "${" + variables[0] + "}"):
                issues.append(f"CAD_PATH: {label}: invalid versioned KiCad library path")
            continue  # Bundled library dependency resolved by the pinned KiCad lane.
        if any(variable != "KIPRJMOD" for variable in variables) or "$" in value.replace(
            "${KIPRJMOD}", ""
        ):
            issues.append(f"CAD_PATH: {label}: undocumented path variable {value!r}")
            continue
        target = Path(value.replace("${KIPRJMOD}", project_dir.as_posix()))
        if not target.is_absolute():
            target = project_dir / target
        try:
            # Collapse relative .. only after anchoring at the project directory.
            normalized = lexical_absolute_path(target)
            relative = normalized.relative_to(root).as_posix()
            dependency = repo_path(root, relative)
            if not dependency.exists():
                raise ValueError("missing dependency")
            if dependency.is_file() and relative not in inventoried_inputs:
                raise ValueError("dependency is not in this project's required_inputs")
            if dependency.is_dir():
                if not any(
                    repo_path_is_within(relative, source, include_directory=True)
                    for source in source_roots
                ):
                    raise ValueError("library directory is outside this project's source_roots")
                exposed = (
                    {
                        child.relative_to(root).as_posix()
                        for child in dependency.rglob("*")
                        if child.is_file()
                        and child.suffix != ".kicad_prl"
                        and child.name != "fp-info-cache"
                    }
                    if exposed_inputs is None
                    else {name for name in exposed_inputs if repo_path_is_within(name, relative)}
                )
                if not exposed:
                    raise ValueError("library directory has no inventoried inputs for this project")
                if unlisted := exposed - inventoried_inputs:
                    raise ValueError(
                        f"library directory exposes unlisted files: {sorted(unlisted)}"
                    )
        except ValueError as exc:
            issues.append(f"CAD_PATH: {label}: {value!r}: {exc}")
    return issues


def check_repository(
    root: Path,
    selected_project_ids: tuple[str, ...] | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> RepositoryPolicyReport:
    """Check shared hygiene plus CAD dependencies for all or selected projects."""
    root = root.resolve()
    selected = None if selected_project_ids is None else frozenset(selected_project_ids)
    issues: list[str] = []
    try:
        if project_configuration_selection is not None:
            project_configuration_selection.require_scope(
                selected_project_ids,
                label="Repository policy",
            )
            project_configuration_selection.require_current(
                root,
                label="Repository policy project configuration",
            )
        registry_snapshot = (
            project_configuration_selection.registry
            if project_configuration_selection is not None
            else load_registry_snapshot(root)
        )
        registry = registry_snapshot.registry
        inventories: set[str] = set()
        selected_roots: set[Path] = set()
        available_ids = {project.id for project in registry.projects}
        if selected is not None and (unknown := selected - available_ids):
            issues.append(f"PROJECT_SELECTION: unknown project IDs: {sorted(unknown)}")
        for project in registry.projects:
            if selected is not None and project.id not in selected:
                continue
            captured = (
                None
                if project_configuration_selection is None
                else project_configuration_selection.project(project.id)
            )
            config = captured.config if captured is not None else load_config(root, project.config)
            directory = repo_path(root, project.project).parent
            selected_roots.add(repo_path(root, project.config).parent)
            inventories.update(config.required_inputs)
            inventoried_inputs = frozenset(config.required_inputs)
            source_roots = frozenset(config.source_roots)
            for name in config.required_inputs:
                path = repo_path(root, name)
                if path.suffix in {".kicad_pcb", ".kicad_mod"} or path.name in {
                    "sym-lib-table",
                    "fp-lib-table",
                }:
                    issues.extend(
                        cad_dependencies(
                            root,
                            path,
                            directory,
                            config.kicad_version.split(".")[0],
                            inventoried_inputs,
                            source_roots,
                        )
                    )
        scan_roots = (
            tuple(root / directory for directory in settings(root).project_roots)
            if selected is None
            else tuple(selected_roots)
        )
        found = {
            path.relative_to(root).as_posix()
            for directory in scan_roots
            if directory.is_dir()
            for path in directory.rglob("*")
            if path.suffix in {".kicad_pro", ".kicad_sch", ".kicad_pcb"}
            and not ephemeral(path.relative_to(root).as_posix())
        }
        issues.extend(f"UNREGISTERED_DESIGN: {name}" for name in sorted(found - inventories))
        result = run_git_text(root, "ls-files", "-z")
        for name in result.stdout.split("\0"):
            if name and generated_artifact(name) and (root / name).exists():
                # A working-tree deletion is the intended fix; CI checks the committed tree.
                issues.append(f"TRACKED_GENERATED_OUTPUT: {name}")
            elif name and ephemeral(name):
                issues.append(f"TRACKED_LOCAL_STATE: {name}")
            elif name and unmanaged_artifact(name):
                issues.append(f"TRACKED_UNMANAGED_ARTIFACT: {name}")
        if project_configuration_selection is not None:
            project_configuration_selection.require_current(
                root,
                label="Repository policy project configuration",
            )
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        issues.append(f"REPOSITORY_LOAD: {exc}")
    return RepositoryPolicyReport(
        status="FAIL" if issues else "PASS",
        issues=tuple(sorted(set(issues))),
    )
