"""Guard ownership, compatibility, and review semantics for foreign PCB reports."""

from __future__ import annotations

import ast
import hashlib
import json
from collections.abc import MutableMapping
from pathlib import Path
from typing import cast, get_args, get_type_hints

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import foreign_pcb_models, models
from kicad_tooling.hwrepo.command_evidence_models import (
    CommandEvidence,
    CommandEvidenceInventory,
)
from kicad_tooling.hwrepo.project_models import (
    KiCadForeignImportSummary,
    ProjectImportReport,
    ToolchainRecord,
)

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_MODEL_NAMES = frozenset({"ForeignFormat", "ForeignPcbReport"})
_SCHEMA_SHA256 = "5741860852700af68f27c8b6eb92af08c0693b7da6fd13dee415a8479ea7998a"


def _passing_conversion_report() -> foreign_pcb_models.ForeignPcbReport:
    board_digest = "b" * 64
    return foreign_pcb_models.ForeignPcbReport(
        status="PASS",
        project_id="demo",
        toolchain_id="kicad-10",
        input_format="altium",
        source_file="imports/board.altium",
        source_sha256="a" * 64,
        toolchain_record=ToolchainRecord(
            id="kicad-10",
            kicad_version="10.0.5",
            image="registry.example/kicad:10.0.5",
            desktop_edit_policy="managed",
            installer_source="official",
            migration_policy="explicit-review",
        ),
        run_directory="build/diagnostics/demo",
        runner="local",
        commands={
            "version": CommandEvidence(
                argv=("kicad-cli", "version"),
                started_utc="2026-12-10T10:00:00Z",
                returncode=0,
                stdout="10.0.5\n",
            ),
            "convert": CommandEvidence(
                argv=("kicad-cli", "pcb", "import"),
                started_utc="2026-12-10T10:00:01Z",
                returncode=0,
            ),
        },
        native_summary=KiCadForeignImportSummary(
            source_format="altium",
            mapped_layers=2,
            errors=(),
            warnings=(),
        ),
        board_sha256=board_digest,
        import_preview=ProjectImportReport(
            status="PASS",
            directory="build/diagnostics/demo/stage",
            source_project="build/diagnostics/demo/stage/demo.kicad_pro",
            dry_run=True,
            copied_sha256={"demo.kicad_pcb": board_digest},
        ),
        next_command="kicad-team template import-project --source demo.kicad_pro",
        next_actions=("Review the converted board before importing it.",),
    )


def _imports(path: Path, module: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and (node.module == module or node.module.endswith(f".{module}"))
        for alias in node.names
    }


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    from_imports = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }
    direct_imports = {
        alias.name.split(".", maxsplit=1)[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    return from_imports | direct_imports


def test_foreign_pcb_model_owner_has_closed_domain_dependencies() -> None:
    owner = _ROOT / "kicad_tooling/hwrepo/foreign_pcb_models.py"

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _imported_modules(owner) == {
        "pydantic",
        "re",
        "typing",
        "command_evidence_models",
        "model_primitives",
        "project_models",
    }
    assert foreign_pcb_models.ForeignPcbReport.__module__ == foreign_pcb_models.__name__
    assert foreign_pcb_models.ForeignFormat.__args__ == (
        "auto",
        "pads",
        "altium",
        "eagle",
        "cadstar",
        "fabmaster",
        "pcad",
        "solidworks",
    )


def test_foreign_pcb_production_consumers_import_from_owner() -> None:
    expected = {
        "kicad_tooling/hwrepo/foreign_pcb.py": _MODEL_NAMES,
        "kicad_tooling/hwrepo/mcp_conversion.py": _MODEL_NAMES,
        "kicad_tooling/hwrepo/mcp_import_tools.py": _MODEL_NAMES,
        "kicad_tooling/ci_hosted.py": {"ForeignPcbReport"},
    }
    for relative_path, names in expected.items():
        assert names <= _imports(_ROOT / relative_path, "foreign_pcb_models")

    registry = _ROOT / "kicad_tooling/hwrepo/models.py"
    violations: list[str] = []
    for source in (_ROOT / "kicad_tooling").rglob("*.py"):
        if source == registry:
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module not in {
                "models",
                "hwrepo.models",
                "kicad_tooling.hwrepo.models",
            }:
                continue
            misplaced = _MODEL_NAMES.intersection(alias.name for alias in node.names)
            if misplaced:
                violations.append(f"{source.relative_to(_ROOT)}:{node.lineno}: {sorted(misplaced)}")

    assert not violations, "Production imports must use the foreign-PCB owner: " + "; ".join(
        violations
    )


def test_registry_identity_schema_and_non_authorizing_round_trip_are_preserved() -> None:
    assert models.ForeignFormat is foreign_pcb_models.ForeignFormat
    assert models.ForeignPcbReport is foreign_pcb_models.ForeignPcbReport

    report = foreign_pcb_models.ForeignPcbReport(
        schema_version="1",
        status="FAIL",
        project_id="demo",
        toolchain_id="kicad-10",
        input_format="auto",
        source_file="imports/board.altium",
        run_directory="build/diagnostics/demo",
    )
    restored = foreign_pcb_models.ForeignPcbReport.model_validate_json(report.model_dump_json())
    assert restored == report
    assert restored.schema_version == "1"
    assert restored.review_required is True
    assert restored.build_authorized is False

    schema = json.dumps(report.model_json_schema(), sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256

    with pytest.raises(ValidationError):
        foreign_pcb_models.ForeignPcbReport(
            status="PASS",
            project_id="../demo",
            toolchain_id="kicad-10",
            input_format="auto",
            source_file="imports/board.altium",
            run_directory="build/diagnostics/demo",
        )

    registry_classes = {
        node.name
        for node in ast.parse((_ROOT / "kicad_tooling/hwrepo/models.py").read_text()).body
        if isinstance(node, ast.ClassDef)
    }
    assert not _MODEL_NAMES.intersection(registry_classes)


def test_success_status_replays_retained_conversion_and_preview_evidence() -> None:
    report = _passing_conversion_report()
    restored = foreign_pcb_models.ForeignPcbReport.model_validate_json(report.model_dump_json())
    assert restored == report
    assert restored.review_required is True
    assert restored.build_authorized is False

    missing_command = report.model_dump(mode="python")
    missing_command["commands"].pop("convert")
    with pytest.raises(ValidationError, match="successful retained import command"):
        foreign_pcb_models.ForeignPcbReport.model_validate(missing_command)

    failed_summary = report.model_dump(mode="python")
    failed_summary["native_summary"]["errors"] = ("unmapped signal",)
    with pytest.raises(ValidationError, match="error-free native import summary"):
        foreign_pcb_models.ForeignPcbReport.model_validate(failed_summary)

    mismatched_preview = report.model_dump(mode="python")
    mismatched_preview["import_preview"]["copied_sha256"]["demo.kicad_pcb"] = "c" * 64
    with pytest.raises(ValidationError, match="captured board digest"):
        foreign_pcb_models.ForeignPcbReport.model_validate(mismatched_preview)

    missing_snapshot = report.model_dump(mode="python")
    missing_snapshot["toolchain_record"] = None
    with pytest.raises(ValidationError, match="selected toolchain record"):
        foreign_pcb_models.ForeignPcbReport.model_validate(missing_snapshot)

    mismatched_version = report.model_dump(mode="python")
    mismatched_version["toolchain_record"]["kicad_version"] = "9.0.0"
    with pytest.raises(ValidationError, match="match the retained toolchain record"):
        foreign_pcb_models.ForeignPcbReport.model_validate(mismatched_version)


def test_schema_one_pass_remains_readable_without_toolchain_snapshot() -> None:
    legacy_report = _passing_conversion_report().model_dump(mode="json")
    legacy_report["schema_version"] = "1"
    legacy_report.pop("toolchain_record")

    restored = foreign_pcb_models.ForeignPcbReport.model_validate_json(json.dumps(legacy_report))
    assert restored.schema_version == "1"
    assert restored.status == "PASS"
    assert restored.toolchain_record is None


def test_foreign_pcb_command_evidence_is_read_only_and_keeps_json_object_shape() -> None:
    command_type_metadata = get_args(
        get_type_hints(foreign_pcb_models.ForeignPcbReport, include_extras=True)["commands"]
    )
    inventory_metadata = get_args(CommandEvidenceInventory)
    assert command_type_metadata[: len(inventory_metadata)] == inventory_metadata
    assert command_type_metadata[-1].default_factory is dict
    report = _passing_conversion_report()
    assert report.commands["version"].returncode == 0
    commands = {
        "convert": CommandEvidence(
            argv=("kicad-cli", "pcb", "import"),
            started_utc="2026-12-05T16:50:00Z",
            returncode=1,
            stderr="conversion failed",
        )
    }
    report = foreign_pcb_models.ForeignPcbReport(
        status="FAIL",
        project_id="demo",
        toolchain_id="kicad-10",
        input_format="altium",
        source_file="imports/board.pcbdoc",
        run_directory="build/diagnostics/demo",
        commands=commands,
    )

    commands.clear()
    assert report.commands["convert"].stderr == "conversion failed"
    with pytest.raises(TypeError):
        cast(MutableMapping[str, CommandEvidence], report.commands)["injected"] = CommandEvidence(
            argv=("kicad-cli", "version"),
            started_utc="2026-12-05T16:50:01Z",
            returncode=0,
        )

    payload = report.model_dump(mode="json")
    assert isinstance(payload["commands"], dict)
    assert payload["commands"]["convert"]["returncode"] == 1
    assert (
        foreign_pcb_models.ForeignPcbReport.model_validate_json(report.model_dump_json()) == report
    )
