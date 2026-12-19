"""Read source-bound schematic ERC project settings."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contracts import read_regular_bytes, repo_path
from .evidence import digest, digest_bytes
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


@dataclass(frozen=True, slots=True)
class SourceBoundErcSettings:
    path: str
    sha256: str
    kicad_version: str
    document: str

    def __post_init__(self) -> None:
        if digest_bytes(self.document.encode("utf-8")) != self.sha256:
            raise ValueError("ERC settings document differs from its source digest")


def source_bound_erc_settings(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> SourceBoundErcSettings | None:
    """Read the current KiCad 10.0 project file only within the source inventory."""
    if config.kind not in {ProjectKind.PCB, ProjectKind.SCHEMATIC} or not (
        config.kicad_version.startswith("10.0.")
        and config.kicad_version.removeprefix("10.0.").isdigit()
    ):
        return None
    relative = str(config.project)
    path = repo_path(root.resolve(), relative)
    expected = source_hashes.get(relative)
    if not path.exists():
        if expected is not None:
            raise ValueError("Source-bound ERC settings disappeared during inspection")
        return None
    if not path.is_file() or expected is None or digest(path) != expected:
        raise ValueError("ERC settings differ from source-bound project inputs")
    content, _ = read_regular_bytes(path)
    if digest_bytes(content) != expected:
        raise ValueError("ERC settings changed during inspection")
    document = content.decode("utf-8")
    if digest(path) != expected:
        raise ValueError("ERC settings changed during inspection")
    return SourceBoundErcSettings(relative, expected, config.kicad_version, document)
