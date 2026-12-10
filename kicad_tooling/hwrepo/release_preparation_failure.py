"""Capture typed failure receipts for partially generated release outputs."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import TypeAlias

from .contracts import FileFingerprint, file_fingerprint, repo_path, write_model
from .evidence import digest
from .model_primitives import Identifier
from .release_contract_models import EvidenceFile
from .release_operation_models import (
    ReleasePreparationFailureReceipt,
    ReleasePreparationRequest,
)
from .source_state_models import SourceState

_TreeEntry: TypeAlias = tuple[str, int, FileFingerprint]


@dataclass(frozen=True, slots=True)
class RetainedOutputInventory:
    """Observed files and the completeness and stability of their capture."""

    files: tuple[EvidenceFile, ...]
    complete: bool
    stable: bool


@dataclass(frozen=True, slots=True)
class _OutputTreeObservation:
    """One no-follow observation of output names and filesystem identities."""

    entries: tuple[_TreeEntry, ...]
    regular_files: tuple[Path, ...]
    complete: bool
    fully_observed: bool


def _observe_output_tree(output: Path) -> _OutputTreeObservation:
    entries: list[_TreeEntry] = []
    regular_files: list[Path] = []
    complete = True
    fully_observed = True
    pending = [output]

    while pending:
        directory = pending.pop()
        try:
            directory_stat = directory.lstat()
            if not stat.S_ISDIR(directory_stat.st_mode):
                return _OutputTreeObservation((), (), False, False)
            relative_directory = directory.relative_to(output).as_posix() or "."
            entries.append(
                (
                    relative_directory,
                    stat.S_IFMT(directory_stat.st_mode),
                    file_fingerprint(directory_stat),
                )
            )
            with os.scandir(directory) as iterator:
                children = sorted(iterator, key=lambda item: item.name)
        except OSError:
            complete = False
            fully_observed = False
            continue

        for child in children:
            path = Path(child.path)
            try:
                child_stat = child.stat(follow_symlinks=False)
            except OSError:
                complete = False
                fully_observed = False
                continue
            relative_path = path.relative_to(output).as_posix()
            mode = stat.S_IFMT(child_stat.st_mode)
            entries.append((relative_path, mode, file_fingerprint(child_stat)))
            if stat.S_ISDIR(child_stat.st_mode):
                pending.append(path)
            elif stat.S_ISREG(child_stat.st_mode):
                if path.name != "preparation-failure.json":
                    regular_files.append(path)
            else:
                complete = False

    return _OutputTreeObservation(
        entries=tuple(sorted(entries)),
        regular_files=tuple(sorted(regular_files)),
        complete=complete,
        fully_observed=fully_observed,
    )


def retained_output_inventory(root: Path, output: Path) -> RetainedOutputInventory:
    """Hash retained files and require matching tree observations around the read.

    ``stable`` means the no-follow tree identities matched before and after the
    per-file stable reads. It is a bounded consistency check, not an atomic
    filesystem snapshot.
    """
    try:
        output = repo_path(root, output.relative_to(root).as_posix())
    except (OSError, ValueError):
        return RetainedOutputInventory((), complete=False, stable=False)
    if output.is_symlink() or not output.is_dir():
        return RetainedOutputInventory((), complete=False, stable=False)

    before = _observe_output_tree(output)
    retained: list[EvidenceFile] = []
    hashing_stable = True
    for path in before.regular_files:
        try:
            retained.append(
                EvidenceFile(
                    path=path.relative_to(root).as_posix(),
                    sha256=digest(path),
                )
            )
        except (OSError, ValueError):
            hashing_stable = False

    after = _observe_output_tree(output)
    stable = (
        before.fully_observed
        and after.fully_observed
        and before.entries == after.entries
        and hashing_stable
    )
    complete = before.complete and after.complete and stable
    return RetainedOutputInventory(tuple(retained), complete=complete, stable=stable)


def write_preparation_failure_receipt(
    root: Path,
    request: ReleasePreparationRequest,
    selected_project_ids: tuple[Identifier, ...],
    source: SourceState,
    output: Path,
    exc: Exception,
) -> Path:
    """Write the source-bound disposition and retained-output capture status."""
    output = repo_path(root, output.relative_to(root).as_posix())
    inventory = retained_output_inventory(root, output)
    receipt_path = output / "preparation-failure.json"
    write_model(
        receipt_path,
        ReleasePreparationFailureReceipt(
            schema_version="3",
            release_id=request.release_id,
            request=request,
            selected_project_ids=selected_project_ids,
            source=source,
            output=output.relative_to(root).as_posix(),
            failure=f"{type(exc).__name__}: {exc}",
            retained_outputs=inventory.files,
            retained_output_inventory_complete=inventory.complete,
            retained_output_inventory_stable=inventory.stable,
        ),
    )
    return receipt_path
