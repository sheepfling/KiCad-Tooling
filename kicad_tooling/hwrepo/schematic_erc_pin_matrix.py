"""Review relaxed core pin conflicts in KiCad's ERC pin matrix."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from .contracts import parse_model_text
from .design_lint_types import Candidate
from .project_models import ProjectConfig
from .schematic_erc_settings import source_bound_erc_settings
from .source_state_models import SourceHashInventory

# KiCad 10 ELECTRICAL_PINTYPE order and PIN_ERROR values.
PIN_TYPES = (
    "input",
    "output",
    "bidirectional",
    "tri_state",
    "passive",
    "free",
    "unspecified",
    "power_in",
    "power_out",
    "open_collector",
    "open_emitter",
    "no_connect",
)
CORE_ERROR_PAIRS = (
    (1, 1),  # output / output
    (1, 8),  # output / power output
    (1, 9),  # output / open collector
    (1, 10),  # output / open emitter
    (3, 8),  # tri-state / power output
    (8, 8),  # power output / power output
    (8, 9),  # power output / open collector
    (8, 10),  # power output / open emitter
)
SUPPORTED_VERSIONS = frozenset({"10.0.0", "10.0.5"})


class _Settings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)


class _Erc(_Settings):
    pin_map: list[list[int]] | None = None


class _Project(_Settings):
    erc: _Erc | None = None


def core_pin_matrix_relaxations(document: str) -> tuple[tuple[str, str, int, int], ...]:
    """Return core default-error pairs relaxed in either matrix direction."""
    project = parse_model_text(document, _Project)
    matrix = project.erc.pin_map if project.erc else None
    if matrix is None:
        return ()
    if len(matrix) != len(PIN_TYPES) or any(len(row) != len(PIN_TYPES) for row in matrix):
        raise ValueError("KiCad ERC pin_map must be a 12 by 12 matrix")
    if any(value not in {0, 1, 2, 3} for row in matrix for value in row):
        raise ValueError("KiCad ERC pin_map contains an unsupported severity")
    return tuple(
        (PIN_TYPES[a], PIN_TYPES[b], matrix[a][b], matrix[b][a])
        for a, b in CORE_ERROR_PAIRS
        if matrix[a][b] != 2 or matrix[b][a] != 2
    )


def core_pin_matrix_relaxation_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[Candidate, ...]:
    """Prompt when a source-bound matrix relaxes a default-error core pair."""
    if config.kicad_version not in SUPPORTED_VERSIONS:
        return ()
    source = source_bound_erc_settings(root, config, source_hashes)
    if source is None:
        return ()
    return tuple(
        Candidate(
            rule_id="schematic.core_pin_conflict_relaxed",
            subject=f"{source.path}#erc/pin_map/{first}/{second}",
            message=f"The ERC pin conflict between {first} and {second} is relaxed. Review the matrix setting.",
            evidence={
                "source_path": (source.path,),
                "source_sha256": (source.sha256,),
                "kicad_version": (source.kicad_version,),
                "pin_types": (first, second),
                "forward_value": (str(forward),),
                "reverse_value": (str(reverse),),
            },
        )
        for first, second, forward, reverse in core_pin_matrix_relaxations(source.document)
    )
