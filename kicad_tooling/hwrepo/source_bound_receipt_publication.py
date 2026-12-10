"""Publish source-bound receipts only after their captured inputs recheck."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TypeVar

from .contract_coach import receipt_directory


class SourceBoundReceiptEvidence(Protocol):
    """Evidence owner that can revalidate the sources for one receipt."""

    @property
    def root(self) -> Path: ...

    def verify(self) -> None: ...


EvidenceT = TypeVar("EvidenceT", bound=SourceBoundReceiptEvidence)


@dataclass(frozen=True, slots=True)
class StagedReceiptDirectory:
    """Final receipt path and its private same-filesystem staging directory."""

    output_directory: Path
    staging_directory: Path


@contextmanager
def _staged_receipt_directory(
    root: Path, project_id: str, output: Path
) -> Generator[StagedReceiptDirectory, None, None]:
    output_directory = receipt_directory(root, project_id, output)
    staging_directory: Path | None = None
    try:
        staging_directory = Path(
            tempfile.mkdtemp(prefix=f".{output_directory.name}.", dir=output_directory.parent)
        )
        yield StagedReceiptDirectory(output_directory, staging_directory)
        output_directory.rmdir()
        staging_directory.replace(output_directory)
    except BaseException:
        if staging_directory is not None:
            shutil.rmtree(staging_directory, ignore_errors=True)
        shutil.rmtree(output_directory, ignore_errors=True)
        raise


@contextmanager
def staged_source_bound_receipt(
    evidence: SourceBoundReceiptEvidence,
    project_id: str,
    output: Path,
) -> Generator[StagedReceiptDirectory, None, None]:
    """Stage a fresh receipt, recheck its evidence, then publish it atomically."""
    with _staged_receipt_directory(evidence.root, project_id, output) as publication:
        yield publication
        evidence.verify()


@contextmanager
def staged_source_bound_receipt_from_factory(
    root: Path,
    project_id: str,
    output: Path,
    evidence_factory: Callable[[StagedReceiptDirectory], EvidenceT],
) -> Generator[tuple[StagedReceiptDirectory, EvidenceT], None, None]:
    """Capture evidence in staging, then recheck it before atomic publication."""
    with _staged_receipt_directory(root, project_id, output) as publication:
        evidence = evidence_factory(publication)
        yield publication, evidence
        evidence.verify()
