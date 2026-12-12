"""Validated command construction for focused CI type checks."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path, PurePosixPath


def validate_typecheck_paths(paths: Sequence[str], repository: Path) -> tuple[str, ...]:
    """Validate repository-relative Python targets used by scoped Pyright runs."""
    root = repository.resolve()
    normalized: list[str] = []
    for value in paths:
        path = PurePosixPath(value)
        if (
            not value
            or path.is_absolute()
            or path.suffix != ".py"
            or path.parts[:1] not in {("kicad_tooling",), ("scripts",)}
            or ".." in path.parts
            or "\\" in value
            or path.as_posix() != value
        ):
            raise ValueError(
                f"typecheck path must be a normalized package or script Python file: {value!r}"
            )
        target = (root / path).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise ValueError(f"typecheck path is missing or outside the repository: {value!r}")
        normalized.append(path.as_posix())
    if len(normalized) != len(set(normalized)):
        raise ValueError("typecheck paths must be unique")
    return tuple(sorted(normalized))


def pyright_command(
    python: str,
    *,
    target_paths: Sequence[str] = (),
    windows: bool = False,
) -> tuple[str, ...]:
    """Build an isolated strict Pyright command; empty targets mean full scope."""
    command = [python, "-I", "-m", "pyright", "--pythonpath", python]
    if windows:
        command.extend(("--pythonplatform", "Windows", "--pythonversion", "3.11"))
    command.extend(target_paths)
    return tuple(command)
