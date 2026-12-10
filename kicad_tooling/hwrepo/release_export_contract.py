"""Canonical evidence inventory contract for source-bound release exports."""

from __future__ import annotations

from collections.abc import Collection

from .command_evidence_models import CommandEvidence
from .project_models import ReleaseExportSettings

_BASE_COMMAND_NAMES = frozenset(
    {
        "version",
        "gerbers",
        "drill",
        "position",
        "bom",
        "schematic_pdf",
        "pcb_pdf",
        "board_stats",
    }
)

_BASE_ARTIFACTS = (
    "assembly/positions.csv",
    "assembly/bom.csv",
    "assembly/purchasing-bom.csv",
    "review/schematic.pdf",
    "review/pcb.pdf",
    "review/board-stats.json",
)

_SUPPLIER_ARTIFACTS = (
    ("odb", "fabrication/board.odb.zip"),
    ("ipc2581", "fabrication/board.ipc2581.zip"),
    ("ipcd356", "fabrication/board.d356"),
)


def required_release_export_command_names(settings: ReleaseExportSettings) -> frozenset[str]:
    """Return the exact command keys required by a release export configuration."""
    return _BASE_COMMAND_NAMES | frozenset(settings.supplier_formats)


def required_release_export_artifacts(settings: ReleaseExportSettings) -> tuple[str, ...]:
    """Return named artifacts required beyond the variable Gerber and drill outputs."""
    supplier_artifacts = dict(_SUPPLIER_ARTIFACTS)
    return (*_BASE_ARTIFACTS, *(supplier_artifacts[name] for name in settings.supplier_formats))


def required_release_export_command_receipts(command_names: Collection[str]) -> tuple[str, ...]:
    """Name the retained JSON receipt required for each captured command."""
    return tuple(f"{name}.command.json" for name in sorted(command_names))


def release_export_commands_succeeded(commands: Collection[CommandEvidence]) -> bool:
    """Report whether every retained release-export command completed without capture errors."""
    return all(command.returncode == 0 and command.error is None for command in commands)


def release_export_inventories_complete(
    settings: ReleaseExportSettings,
    command_names: Collection[str],
    artifact_paths: Collection[str],
) -> bool:
    """Check command coverage and the required named fabrication/evidence outputs."""
    commands = frozenset(command_names)
    artifacts = frozenset(artifact_paths)
    return (
        commands == required_release_export_command_names(settings)
        and set(required_release_export_artifacts(settings)) <= artifacts
        and set(required_release_export_command_receipts(commands)) <= artifacts
        and any(path.endswith(".gbr") for path in artifacts)
        and any(path.endswith(".drl") for path in artifacts)
    )
