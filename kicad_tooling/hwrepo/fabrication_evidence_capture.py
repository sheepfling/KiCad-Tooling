"""Capture fabrication inputs once for hashing and source-bound review."""

from __future__ import annotations

import stat
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from .artifact_access import file_fingerprint, read_regular_bytes
from .evidence import digest, digest_bytes

FileFingerprint = tuple[int, int, int, int, int]


@dataclass(frozen=True, slots=True)
class CapturedFabricationFile:
    """Bytes and filesystem identity observed together for one fabrication input."""

    path: Path
    content: bytes
    sha256: str
    fingerprint: FileFingerprint

    @property
    def name(self) -> str:
        return self.path.name

    def assert_unchanged(self) -> None:
        """Reject replacement or mutation after the parser consumed captured bytes."""
        current = self.path.lstat()
        if not stat.S_ISREG(current.st_mode) or file_fingerprint(current) != self.fingerprint:
            raise ValueError(f"Fabrication input changed after capture: {self.path.name}")


@dataclass(frozen=True, slots=True)
class CapturedFabricationInputs:
    """Typed evidence route shared by the drill and copper reviewers."""

    d356: CapturedFabricationFile | None
    gerbers: tuple[CapturedFabricationFile, ...]
    drills: tuple[CapturedFabricationFile, ...]

    def files(self) -> tuple[CapturedFabricationFile, ...]:
        return tuple(file for file in (self.d356, *self.gerbers, *self.drills) if file is not None)

    def assert_unchanged(self) -> None:
        for file in self.files():
            file.assert_unchanged()


@dataclass(frozen=True, slots=True)
class FabricationReviewPaths:
    """Filesystem selection for the fabrication reviews enabled by a project."""

    d356_path: Path | None
    gerber_paths: tuple[Path, ...]
    drill_paths: tuple[Path, ...]

    def capture(self) -> CapturedFabricationInputs:
        return capture_fabrication_inputs(self.d356_path, self.gerber_paths, self.drill_paths)


def select_fabrication_review_paths(
    output: Path, *, copper_enabled: bool, drill_enabled: bool
) -> FabricationReviewPaths:
    """Select the exact review input inventory beneath one release output."""
    fabrication = output / "fabrication"
    if not copper_enabled and not drill_enabled:
        return FabricationReviewPaths(None, (), ())
    gerbers = tuple(sorted(fabrication.glob("*.gbr"))) if copper_enabled else ()
    drills = tuple(sorted(fabrication.glob("*.drl"))) if drill_enabled else ()
    return FabricationReviewPaths(
        fabrication / "board.d356",
        gerbers,
        drills,
    )


def verify_fabrication_review_inputs_unchanged(
    output: Path,
    paths: FabricationReviewPaths,
    evidence: CapturedFabricationInputs,
    *,
    copper_enabled: bool,
    drill_enabled: bool,
) -> None:
    """Check both captured file identities and the selected source inventory."""
    evidence.assert_unchanged()
    current = select_fabrication_review_paths(
        output, copper_enabled=copper_enabled, drill_enabled=drill_enabled
    )
    if paths != current:
        raise ValueError("Fabrication review input inventory changed after capture")


def captured_artifact_hashes(
    output: Path, evidence: CapturedFabricationInputs | None
) -> dict[str, str]:
    """Map captured bytes to the same relative names written into export receipts."""
    if evidence is None:
        return {}
    return {file.path.relative_to(output).as_posix(): file.sha256 for file in evidence.files()}


def artifact_hashes_for_release(
    output: Path, evidence: CapturedFabricationInputs | None
) -> dict[str, str]:
    """Hash release outputs while reusing the exact bytes consumed by review."""
    captured_hashes = captured_artifact_hashes(output, evidence)
    return {
        path.relative_to(output).as_posix(): (
            captured_hashes[path.relative_to(output).as_posix()]
            if path.relative_to(output).as_posix() in captured_hashes
            else digest(path)
        )
        for path in sorted(output.rglob("*"))
        if path.is_file()
    }


def require_captured_artifacts_receipted(
    output: Path, evidence: CapturedFabricationInputs | None, receipt_hashes: Mapping[str, str]
) -> None:
    """Reject review inputs omitted from the release artifact receipt."""
    captured_names = captured_artifact_hashes(output, evidence).keys()
    if not captured_names <= receipt_hashes.keys():
        raise ValueError("Release receipt omits a fabrication input used by review")


def capture_fabrication_file(path: Path) -> CapturedFabricationFile:
    """Read a regular fabrication artifact through the shared stable-read service."""
    content, state = read_regular_bytes(path)
    return CapturedFabricationFile(
        path=path,
        content=content,
        sha256=digest_bytes(content),
        fingerprint=file_fingerprint(state),
    )


def capture_fabrication_inputs(
    d356_path: Path | None,
    gerber_paths: Iterable[Path] = (),
    drill_paths: Iterable[Path] = (),
) -> CapturedFabricationInputs:
    """Capture each selected source once, in stable path order."""
    selected_gerbers = tuple(sorted(gerber_paths))
    selected_drills = tuple(sorted(drill_paths))
    selected_paths = ((d356_path,) if d356_path is not None else ()) + (
        selected_gerbers + selected_drills
    )
    if len(selected_paths) != len(set(selected_paths)):
        raise ValueError("Fabrication evidence paths must be unique")
    d356 = capture_fabrication_file(d356_path) if d356_path is not None else None
    gerbers = tuple(capture_fabrication_file(path) for path in selected_gerbers)
    drills = tuple(capture_fabrication_file(path) for path in selected_drills)
    return CapturedFabricationInputs(d356=d356, gerbers=gerbers, drills=drills)
