"""Commit reviewed CAD source edits together with their operation receipt."""

from __future__ import annotations

import difflib
import os
import shutil
import tempfile
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .content_digest import digest_bytes
from .contract_coach import receipt_directory_path
from .model_primitives import RepositoryPath
from .part_selection_sources import require_part_cad_preconditions_current
from .parts_workflow import local_path
from .source_state_models import SourcePreconditionInventory


@dataclass(frozen=True, slots=True)
class CadSourceEdit:
    """One reviewed replacement or creation of project-local CAD source bytes."""

    path: RepositoryPath
    before: bytes | None
    after: bytes


@dataclass(slots=True)
class StagedCadReceipt:
    """A verified file set staged beside its reserved final receipt directory."""

    output_directory: Path
    staging_directory: Path
    published: bool = False

    def write(self, artifacts: Mapping[str, bytes]) -> None:
        """Write and verify an exact flat receipt inventory."""
        if not artifacts:
            raise ValueError("CAD receipt must contain at least one artifact")
        expected = dict(artifacts)
        for name, content in expected.items():
            if (
                not name
                or name in {".", ".."}
                or PurePosixPath(name).parts != (name,)
                or "\\" in name
            ):
                raise ValueError("CAD receipt artifact names and contents must be flat byte files")
            (self.staging_directory / name).write_bytes(content)
        actual_names = tuple(sorted(path.name for path in self.staging_directory.iterdir()))
        if actual_names != tuple(sorted(expected)):
            raise ValueError("CAD receipt contains an unexpected artifact inventory")
        for name, content in expected.items():
            artifact = self.staging_directory / name
            if not artifact.is_file() or artifact.read_bytes() != content:
                raise ValueError(f"CAD receipt artifact changed while writing: {name}")

    def publish(self) -> None:
        """Replace the empty output reservation with the complete staged receipt."""
        if self.published:
            raise RuntimeError("CAD receipt was already published")
        self.output_directory.rmdir()
        self.staging_directory.replace(self.output_directory)
        self.published = True


def require_empty_cad_receipt(root: Path, output: Path) -> Path:
    """Require a caller-reserved, empty output directory under ignored build/."""
    root = root.resolve()
    output_directory = local_path(root, output)
    if (
        not output_directory.is_relative_to(root / "build")
        or output_directory == root / "build"
        or not output_directory.is_dir()
        or any(output_directory.iterdir())
    ):
        raise ValueError("CAD operation requires a fresh empty receipt under build/")
    return receipt_directory_path(root, output_directory)


@contextmanager
def staged_cad_receipt(root: Path, output: Path) -> Generator[StagedCadReceipt, None, None]:
    """Stage a complete CAD receipt and remove partial output on failure."""
    output_directory = require_empty_cad_receipt(root, output)
    staging_directory: Path | None = None
    publication: StagedCadReceipt | None = None
    try:
        staging_directory = Path(
            tempfile.mkdtemp(prefix=f".{output_directory.name}.", dir=output_directory.parent)
        )
        publication = StagedCadReceipt(output_directory, staging_directory)
        yield publication
        if not publication.published:
            raise RuntimeError("CAD receipt left its staging scope without publication")
    except BaseException:
        if staging_directory is not None:
            shutil.rmtree(staging_directory, ignore_errors=True)
        if publication is None or not publication.published:
            shutil.rmtree(output_directory, ignore_errors=True)
        raise


def apply_cad_source_edits(
    root: Path,
    project_id: str,
    preconditions: SourcePreconditionInventory,
    edits: tuple[CadSourceEdit, ...],
    *,
    publish_receipt: Callable[[], None],
) -> None:
    """Apply checked source edits and roll them back if receipt publication fails."""
    root = root.resolve()
    expected = dict(preconditions)
    applied: list[CadSourceEdit] = []
    created_directories: set[Path] = set()
    with tempfile.TemporaryDirectory(prefix=".cad-source-", dir=root / "build") as temporary:
        stage = Path(temporary)
        for index, edit in enumerate(edits):
            staged = stage / str(index)
            staged.write_bytes(edit.after)
            target = local_path(root, Path(edit.path))
            if target.exists():
                staged.chmod(target.stat().st_mode)
        try:
            for index, edit in enumerate(edits):
                require_part_cad_preconditions_current(root, project_id, expected)
                target = local_path(root, Path(edit.path))
                current = target.read_bytes() if target.exists() else None
                if current != edit.before:
                    raise ValueError(f"{edit.path} changed since preview")
                parent = target.parent
                missing: list[Path] = []
                while parent != root and not parent.exists():
                    missing.append(parent)
                    parent = parent.parent
                created_directories.update(missing)
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(stage / str(index), target)
                applied.append(edit)
                expected[edit.path] = digest_bytes(edit.after)
            require_part_cad_preconditions_current(root, project_id, expected)
            shutil.rmtree(stage)
            publish_receipt()
        except BaseException as error:
            failures: list[str] = []
            try:
                stage.mkdir(exist_ok=True)
            except OSError as failure:
                failures.append(f"could not prepare source rollback staging: {failure}")
            for index, edit in enumerate(reversed(applied)):
                try:
                    target = local_path(root, Path(edit.path))
                    if not target.is_file() or digest_bytes(target.read_bytes()) != digest_bytes(
                        edit.after
                    ):
                        raise ValueError(f"{edit.path} changed externally; retained for recovery")
                    if edit.before is None:
                        target.unlink()
                    else:
                        saved = stage / f"restore-{index}"
                        saved.write_bytes(edit.before)
                        saved.chmod(target.stat().st_mode)
                        os.replace(saved, target)
                except (OSError, ValueError) as failure:
                    failures.append(str(failure))
            for directory in sorted(
                created_directories, key=lambda item: len(item.parts), reverse=True
            ):
                try:
                    directory.rmdir()
                except FileNotFoundError:
                    pass
                except OSError as failure:
                    failures.append(f"could not remove empty directory {directory}: {failure}")
            if failures:
                raise ValueError(
                    f"CAD source transaction failed: {error}. Recovery needs review: "
                    + "; ".join(failures)
                ) from error
            raise


def render_cad_source_diff(
    edits: tuple[CadSourceEdit, ...],
    *,
    text_suffixes: frozenset[str] | None = None,
    summary_suffixes: frozenset[str] = frozenset({".wrl"}),
) -> str:
    """Render the byte-level import summary used by both CAD workflows."""
    chunks: list[str] = []
    for edit in edits:
        suffix = Path(edit.path).suffix
        if suffix in summary_suffixes or (
            text_suffixes is not None and suffix not in text_suffixes
        ):
            chunks.append(
                f"Import {edit.path} ({len(edit.after)} bytes; SHA256 {digest_bytes(edit.after)})\n"
            )
        else:
            chunks.append(
                "".join(
                    difflib.unified_diff(
                        (edit.before or b"").decode("utf-8").splitlines(keepends=True),
                        edit.after.decode("utf-8").splitlines(keepends=True),
                        fromfile="a/" + edit.path,
                        tofile="b/" + edit.path,
                    )
                )
            )
    return "".join(chunks)
