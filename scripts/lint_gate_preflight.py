"""Check changed Python files before creating a prerelease lint tag."""

import subprocess
import sys
from pathlib import Path

from kicad_tooling.lint_gate_changed_python import changed_lint_python_paths

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    paths = changed_lint_python_paths(ROOT)
    if not paths:
        print("No changed Python files in CI roots.")
        return 0
    for arguments in (("format", "--check"), ("check", "--no-cache")):
        command = (sys.executable, "-I", "-m", "ruff", *arguments, *paths)
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
