"""Run isolated native commands used by named-variant PCB capture."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from .command_evidence_models import CommandEvidence
from .contract_coach import run_command


def run_variant_export(
    root: Path,
    output: Path,
    image: str,
    command: tuple[str, ...],
) -> CommandEvidence:
    """Run one native KiCad CLI export inside the selected image."""
    return run_variant_native_command(root, output, image, "kicad-cli", command)


def run_variant_native_command(
    root: Path,
    output: Path,
    image: str,
    entrypoint: str,
    command: tuple[str, ...],
) -> CommandEvidence:
    """Run one no-network, read-only native command with a captured output mount."""
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    docker = shutil.which("docker") if sys.platform == "win32" else None
    return run_command(
        root,
        (
            docker or "docker",
            "run",
            "--rm",
            "--platform",
            "linux/amd64",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,nosuid,nodev,size=64m",
            *user,
            "-e",
            "HOME=/tmp",
            "-v",
            f"{root}:/work:ro",
            "-v",
            f"{output}:/output:rw",
            "-w",
            "/work",
            "--entrypoint",
            entrypoint,
            image,
            *command,
        ),
        timeout=600,
    )


def require_variant_export(
    command: CommandEvidence,
    output: Path,
    variant: str,
    label: str,
) -> None:
    """Reject failed commands and missing output files before parsing."""
    if command.returncode != 0 or command.error is not None or not output.is_file():
        detail = command.error or command.stderr.strip() or "output file is missing"
        raise ValueError(f"KiCad {label} export for {variant!r} failed: {detail[:300]}")
