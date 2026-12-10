"""Guard interface and library catalog model ownership and compatibility."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import (
    interface_catalog_models,
    library_catalog_models,
    models,
)

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_INTERFACE_NAMES = ("InterfacePin", "InterfaceRecord", "InterfacesCatalog")
_LIBRARY_NAMES = ("LibraryRecord", "LibrariesCatalog", "LibrarySbom")
_MODEL_OWNERS = {
    **{name: interface_catalog_models for name in _INTERFACE_NAMES},
    **{name: library_catalog_models for name in _LIBRARY_NAMES},
}
_SCHEMA_SHA256 = {
    "InterfacePin": "8fc4e787ad76b23b629770b789c01a05d6b2e48235399ef4207d1c082adf649f",
    "InterfaceRecord": "4018a02d069750ba246312fd594fc32289b09873b5b9766ab035cb915055ca24",
    "InterfacesCatalog": "c6cf639b32b3c73f991befab160ff56442700c4bc1b34c147bfbd36194a0b2d2",
    "LibraryRecord": "039d8ba2a88283bd6cc6279426bd77a3348cb2e8688305084e751702cdb161f6",
    "LibrariesCatalog": "30fd79a7a3056a7c571944099ef3320d8e0a6e078c1735be810a20b4b04a876a",
    "LibrarySbom": "7344f791373e336b3b996546f79b560adb47b5364e635992c5e147d66c13930b",
}


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_catalog_model_owners_have_narrow_dependencies_and_reviewable_size() -> None:
    interface_owner = _ROOT / "kicad_tooling/hwrepo/interface_catalog_models.py"
    library_owner = _ROOT / "kicad_tooling/hwrepo/library_catalog_models.py"

    assert len(interface_owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _imports(interface_owner) == {
        "pydantic",
        "connector_peer_pin_models",
        "model_primitives",
    }
    assert len(library_owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _imports(library_owner) == {"typing", "model_primitives"}

    for name, owner in _MODEL_OWNERS.items():
        assert getattr(owner, name).__module__ == owner.__name__


def test_production_consumers_import_catalog_models_from_their_owners() -> None:
    model_names = set(_MODEL_OWNERS)
    violations: list[str] = []

    for path in (_ROOT / "kicad_tooling").rglob("*.py"):
        if path == _ROOT / "kicad_tooling/hwrepo/models.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module not in {
                "models",
                "hwrepo.models",
                "kicad_tooling.hwrepo.models",
            }:
                continue
            imported = model_names.intersection(alias.name for alias in node.names)
            if imported:
                violations.append(f"{path.relative_to(_ROOT)}:{node.lineno}: {sorted(imported)}")

    assert not violations, "Import catalog contracts from their owners: " + "; ".join(violations)


def test_compatibility_exports_keep_identity_and_pre_move_json_schemas() -> None:
    for name, owner in _MODEL_OWNERS.items():
        model = getattr(owner, name)
        assert getattr(models, name) is model
        schema = json.dumps(model.model_json_schema(), sort_keys=True, separators=(",", ":"))
        assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256[name]

    pin = interface_catalog_models.InterfacePin(
        number="1",
        signal="SCL",
        direction="bidirectional",
        voltage_domain="3V3",
        mating="connector",
        orientation="normal",
        mechanical_clearance="reviewed",
    )
    interface = interface_catalog_models.InterfaceRecord(
        id="demo-interface",
        revision="1",
        pins=(pin,),
    )
    assert (
        interface_catalog_models.InterfaceRecord.model_validate_json(interface.model_dump_json())
        == interface
    )

    library = library_catalog_models.LibraryRecord(
        id="demo-library",
        version="1",
        path="libraries/demo",
        owner="team",
        status="approved",
        provenance_path="docs/provenance.md",
        provenance_sha256="0" * 64,
        licensing_path="LICENSE",
        licensing_sha256="1" * 64,
    )
    sbom = library_catalog_models.LibrarySbom(libraries=(library,))
    assert library_catalog_models.LibrarySbom.model_validate_json(sbom.model_dump_json()) == sbom
