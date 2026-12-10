"""Source-bound identity contracts for direct import diagnosis."""

from __future__ import annotations

import ast
import hashlib
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo import diagnostics
from kicad_tooling.hwrepo.contracts import repo_path
from kicad_tooling.hwrepo.diagnostic_import_input_identity_models import (
    ImportDiagnosticInputIdentityManifest,
)
from kicad_tooling.hwrepo.diagnostic_journal import DiagnosticJournal
from kicad_tooling.hwrepo.diagnostic_operation_models import ImportDiagnosticRequest
from kicad_tooling.hwrepo.discovery import load_registry
from kicad_tooling.hwrepo.importing import import_project
from tests.support import reference_root

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).resolve().parents[1]


def _source_tree(directory: Path) -> tuple[Path, Path]:
    source = directory / "incoming"
    source.mkdir()
    project = source / "legacy.kicad_pro"
    board = source / "legacy.kicad_pcb"
    project.write_text("{}", encoding="utf-8")
    board.write_text("(kicad_pcb)", encoding="utf-8")
    return project, board


def _request(project: Path) -> ImportDiagnosticRequest:
    return ImportDiagnosticRequest(
        source=project,
        project_id="import-identity",
        toolchain_id="kicad-10.0.5",
    )


def test_import_diagnosis_journals_a_typed_source_identity_manifest(tmp_path: Path) -> None:
    root = reference_root()
    project, board = _source_tree(tmp_path)
    journal = DiagnosticJournal(root, "import-identity", output=tmp_path / "journal")

    result = diagnostics.diagnose_import_request(root, _request(project), journal)

    assert result.status == "PASS", result.findings
    manifest = ImportDiagnosticInputIdentityManifest.model_validate_json(
        (journal.directory / "import-input-identity.json").read_text(encoding="utf-8")
    )
    preview = import_project(root, project, "import-identity", "kicad-10.0.5", dry_run=True)
    roles = {(item.role, item.path): item.sha256 for item in manifest.inputs}
    assert manifest.closeout_state == "CURRENT"
    assert manifest.capture_state == "CAPTURED"
    assert manifest.source_project == project.resolve()
    assert manifest.source_root == project.parent.resolve()
    assert manifest.repository_layout_state in {"AUTHORED", "DEFAULTED"}
    assert manifest.selected_kicad_version == "10.0.5"
    assert manifest.destination_absent is True
    assert (
        manifest.preview_report_sha256
        == hashlib.sha256((journal.directory / "import-preview.json").read_bytes()).hexdigest()
    )
    assert "legacy.kicad_pcb" in manifest.cad_input_paths
    assert roles[("copied_source", board.resolve())] == preview.copied_sha256["legacy.kicad_pcb"]
    assert roles[("cad_parser_input", board.resolve())] == preview.copied_sha256["legacy.kicad_pcb"]
    catalog = repo_path(root, load_registry(root).catalogs.toolchains)
    assert any(
        item.role == "toolchains_catalog" and item.path == catalog for item in manifest.inputs
    )
    assert not (root / "projects/import-identity").exists()


@pytest.mark.parametrize("mutation", ("cad-source", "catalog", "membership"))
def test_import_diagnosis_closeout_rejects_changed_inputs(
    tmp_path: Path,
    mutation: str,
) -> None:
    root = tmp_path / "repository"
    shutil.copytree(reference_root(), root, ignore=shutil.ignore_patterns(".git"))
    project, board = _source_tree(tmp_path)
    journal = DiagnosticJournal(
        root,
        "import-identity",
        output=tmp_path / f"journal-{mutation}",
    )
    catalog = repo_path(root, load_registry(root).catalogs.toolchains)
    original = diagnostics.cad_dependencies

    def mutate_during_cad(
        source_root: Path,
        path: Path,
        project_dir: Path,
        major: str,
        inventoried_inputs: frozenset[str],
        source_roots: frozenset[str],
        exposed_inputs: frozenset[str] | None = None,
        source_bytes: bytes | None = None,
    ) -> list[str]:
        if mutation == "cad-source":
            board.write_text(
                '(kicad_pcb (model "${KIPRJMOD}/late.step"))',
                encoding="utf-8",
            )
        elif mutation == "catalog":
            catalog.write_bytes(catalog.read_bytes() + b"\n")
        else:
            (project.parent / "late.kicad_mod").write_text('(footprint "late")', encoding="utf-8")
        return original(
            source_root,
            path,
            project_dir,
            major,
            inventoried_inputs,
            source_roots,
            exposed_inputs=exposed_inputs,
            source_bytes=source_bytes,
        )

    with patch("kicad_tooling.hwrepo.diagnostics.cad_dependencies", side_effect=mutate_during_cad):
        result = diagnostics.diagnose_import_request(root, _request(project), journal)

    manifest = ImportDiagnosticInputIdentityManifest.model_validate_json(
        (journal.directory / "import-input-identity.json").read_text(encoding="utf-8")
    )
    codes = {item.code for item in result.findings}
    assert result.status == "NEEDS_WORK"
    assert manifest.closeout_state == "STALE"
    if mutation == "catalog":
        assert "STALE_IMPORT_CONFIGURATION" in codes
    else:
        assert "STALE_IMPORT_SOURCE" in codes
    if mutation == "cad-source":
        assert not any("late.step" in item.observed for item in result.findings)


def test_import_identity_has_a_dedicated_small_owner() -> None:
    owners = (
        _ROOT / "kicad_tooling/hwrepo/diagnostic_import_input_identity.py",
        _ROOT / "kicad_tooling/hwrepo/diagnostic_import_input_identity_models.py",
        Path(__file__),
    )
    assert all(len(path.read_text(encoding="utf-8").splitlines()) < 500 for path in owners)

    coordinator = ast.parse(
        (_ROOT / "kicad_tooling/hwrepo/diagnostics.py").read_text(encoding="utf-8")
    )
    imports = {node.module for node in coordinator.body if isinstance(node, ast.ImportFrom)}
    assert "diagnostic_import_input_identity" in imports
    assert "diagnostic_import_input_identity_models" not in imports
