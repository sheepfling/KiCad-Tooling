"""Resolve changed Python files for a local lint-gate preflight."""

from pathlib import Path, PurePosixPath

from .git import run_git_bytes

_ROOTS = frozenset({"kicad_tooling", "tests", "scripts"})


def changed_lint_python_paths(repository: Path) -> tuple[str, ...]:
    """Include staged, unstaged and untracked files within CI's Python roots."""
    commands = (
        ("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"),
        ("diff", "--name-only", "--diff-filter=ACMR", "-z"),
        ("ls-files", "--others", "--exclude-standard", "-z"),
    )
    paths: set[str] = set()
    for command in commands:
        for raw in run_git_bytes(repository, *command).stdout.split(b"\0"):
            if not raw:
                continue
            relative = raw.decode("utf-8")
            path = PurePosixPath(relative)
            if path.parts[0] not in _ROOTS or path.suffix != ".py":
                continue
            source = repository / relative
            if source.is_symlink() or not source.resolve().is_relative_to(repository.resolve()):
                raise ValueError(f"Changed Python file is linked outside the preflight: {relative}")
            if source.is_file():
                paths.add(relative)
    return tuple(sorted(paths))
