"""Keep sourced-bundle inspection in its domain owner."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def _imports(path: Path) -> set[tuple[str, str, str | None]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        (node.module, alias.name, alias.asname)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
        for alias in node.names
    }


def test_bundle_inspection_has_a_small_owner_and_step_uses_it_directly() -> None:
    owner = _ROOT / "kicad_tooling/hwrepo/cad_bundle_inspection.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500

    library_imports = _imports(_ROOT / "kicad_tooling/hwrepo/cad_library.py")
    assert {
        ("cad_bundle_inspection", name, alias)
        for name, alias in (
            ("CadBundleManifestCapture", None),
            ("capture_bundle_manifest", None),
            ("inspect_bundle", None),
            ("inspect_named_symbol", None),
            ("normalize_native_footprint", "_native_footprint"),
            ("require_unlinked_bundle_directory", "_unlinked_directory"),
            ("validate_bundle", None),
        )
    }.issubset(library_imports)

    step_imports = _imports(_ROOT / "kicad_tooling/hwrepo/cad_step.py")
    assert {
        ("cad_bundle_inspection", "inspect_bundle", None),
        ("cad_bundle_inspection", "normalize_native_footprint", None),
    }.issubset(step_imports)
    assert not any(module == "cad_library" for module, _, _ in step_imports)
