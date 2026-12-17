"""Source-bound extraction of board-file settings used by PCB DRC lint."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contracts import read_regular_bytes, repo_path
from .evidence import digest, digest_bytes
from .kicad_sexpr import sexpr_field, sexpr_nodes, sexpr_root
from .pcb_drc_measurements import distance_nanometers
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


@dataclass(frozen=True, slots=True)
class SourceBoundPcbBoardSettings:
    """Current, source-hashed KiCad board settings used by PCB lint rules."""

    board_path: str
    source_sha256: str
    kicad_version: str
    document: str


def source_bound_pcb_board_settings(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> SourceBoundPcbBoardSettings | None:
    """Read the adjacent PCB only when it belongs to the hashed project sources."""
    if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return None
    relative = Path(config.project).with_suffix(".kicad_pcb").as_posix()
    root = root.resolve()
    board_file = repo_path(root, relative)
    expected_hash = source_hashes.get(relative)
    if not board_file.exists():
        if expected_hash is not None:
            raise ValueError("Source-bound KiCad board settings disappeared during inspection")
        return None
    if not board_file.is_file():
        raise ValueError("KiCad board settings path is not a regular file")
    if expected_hash is None:
        raise ValueError("KiCad board settings are outside source-bound project inputs")
    if digest(board_file) != expected_hash:
        raise ValueError("KiCad board settings differ from source-bound project inputs")
    try:
        content, _ = read_regular_bytes(board_file)
        if digest_bytes(content) != expected_hash:
            raise ValueError("KiCad board settings changed during design-lint inspection")
        document = content.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"{relative}: could not read KiCad board settings: {exc}") from exc
    if digest(board_file) != expected_hash:
        raise ValueError("KiCad board settings changed during design-lint inspection")
    return SourceBoundPcbBoardSettings(
        board_path=relative,
        source_sha256=expected_hash,
        kicad_version=config.kicad_version,
        document=document,
    )


def configured_minimum_solder_mask_sliver_nm(document: str) -> int | None:
    """Read the KiCad setup/solder_mask_min_width value in integer nanometers."""
    board = sexpr_root(document, "kicad_pcb")
    setup_nodes = sexpr_nodes(document, board, "setup")
    if len(setup_nodes) != 1:
        raise ValueError("Expected one setup node in KiCad PCB source")
    values = sexpr_field(document, setup_nodes[0], "solder_mask_min_width", required=False)
    if not values:
        return None
    if len(values) != 1:
        raise ValueError("Expected one KiCad minimum solder-mask sliver value")
    return distance_nanometers(values[0], "KiCad minimum solder-mask sliver")


def configured_board_thickness_nm(document: str) -> int | None:
    """Read the saved nominal PCB thickness, when explicitly present."""
    board = sexpr_root(document, "kicad_pcb")
    general = sexpr_nodes(document, board, "general")
    if len(general) > 1:
        raise ValueError("Expected at most one KiCad general node")
    if not general:
        return None
    values = sexpr_field(document, general[0], "thickness", required=False)
    if not values:
        return None
    if len(values) != 1:
        raise ValueError("Expected one KiCad board thickness")
    thickness = distance_nanometers(values[0], "KiCad board thickness")
    if thickness <= 0:
        raise ValueError("KiCad board thickness must be positive")
    return thickness
