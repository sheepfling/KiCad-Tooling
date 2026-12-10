"""Validation integration for custom DRC compilation evidence."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from kicad_tooling.hwrepo import native_project_validation as native_validation
from kicad_tooling.hwrepo.models import CommandEvidence, DesignLintPolicy
from kicad_tooling.hwrepo.netlist_identity_models import NetlistIdentityReport
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_manifest,
)
from kicad_tooling.validate import validate
from tests.json_types import JsonObject
from tests.support import commit_test_baseline, initialize_git
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(("emit_sentinel", "expected_status"), ((True, "PASS"), (False, "FAIL")))
def test_project_validation_requires_compilation_proof_when_rules_file_exists(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    emit_sentinel: bool,
    expected_status: str,
) -> None:
    root, _ = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(),
        project_id="fixture",
        custom_rules_source="synthetic source\n",
    )
    rules_relative = "projects/fixture/kicad/fixture.kicad_dru"
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    initialize_git(root)
    commit_test_baseline(root)
    config = capture_project_configuration_by_manifest(
        root,
        "projects/fixture/project.json",
    ).config
    source_hashes = {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in config.required_inputs
    }

    def execute(argv: tuple[str, ...], _cwd: Path, output: Path, name: str) -> CommandEvidence:
        if name == "version":
            return CommandEvidence(
                argv=argv,
                started_utc="2026-10-19T00:00:00+00:00",
                returncode=0,
                stdout="10.0.5\n",
            )
        if name == "native-command":
            staged_board = Path(argv[-1])
            staged_rules = staged_board.with_suffix(".kicad_dru").read_text(encoding="utf-8")
            match = re.findall(
                r'\(rule "(KTT_DRC_RULE_COMPILE_SENTINEL_[A-Za-z0-9_]+)"', staged_rules
            )
            assert len(match) == 1
            violations = (
                [
                    {
                        "type": "clearance",
                        "description": f"Custom rule {match[0]} violated",
                        "severity": "error",
                        "items": [],
                    }
                ]
                if emit_sentinel
                else []
            )
            Path(argv[argv.index("--output") + 1]).write_text(
                json.dumps(
                    {
                        "source": str(staged_board),
                        "kicad_version": "10.0.5",
                        "violations": violations,
                    }
                ),
                encoding="utf-8",
            )
            command = CommandEvidence(
                argv=argv,
                started_utc="2026-10-19T00:00:00+00:00",
                returncode=5 if emit_sentinel else 0,
            )
        elif name in {"erc", "drc"}:
            report: JsonObject = {
                "$schema": f"https://schemas.kicad.org/{name}.v1.json",
                "kicad_version": "10.0.5",
                "included_severities": ["error", "warning", "exclusion"],
                "ignored_checks": [],
            }
            if name == "erc":
                report["sheets"] = [{"violations": []}]
            else:
                report.update({"violations": [], "unconnected_items": [], "schematic_parity": []})
            (output / f"{name}.json").write_text(json.dumps(report), encoding="utf-8")
            command = CommandEvidence(
                argv=argv,
                started_utc="2026-10-19T00:00:00+00:00",
                returncode=0,
            )
        elif name == "schematic_svg":
            directory = output / "schematic"
            directory.mkdir()
            (directory / "sheet.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
            )
            command = CommandEvidence(
                argv=argv,
                started_utc="2026-10-19T00:00:00+00:00",
                returncode=0,
            )
        elif name == "pcb_svg":
            (output / "pcb.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
            )
            command = CommandEvidence(
                argv=argv,
                started_utc="2026-10-19T00:00:00+00:00",
                returncode=0,
            )
        elif name == "netlist":
            (output / "netlist.xml").write_text("<export/>", encoding="utf-8")
            command = CommandEvidence(
                argv=argv,
                started_utc="2026-10-19T00:00:00+00:00",
                returncode=0,
            )
        else:
            raise AssertionError(f"Unexpected validation command: {name}")
        if name == "native-command":
            (output / f"{name}.command.json").write_text(
                command.model_dump_json(indent=2), encoding="utf-8"
            )
        return command

    monkeypatch.setattr(native_validation, "cli_executable", lambda _cli: "fake-kicad-cli")
    monkeypatch.setattr(native_validation, "execute", execute)
    monkeypatch.setattr(native_validation, "hash_project_sources", lambda *_args: source_hashes)
    monkeypatch.setattr(native_validation, "check_netlist_contract", lambda *_args: None)
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.product_netlist_identity.check_project_netlist_capture",
        lambda *_args, **_kwargs: NetlistIdentityReport(status="PASS"),
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.product.check",
        lambda *_args, **_kwargs: SimpleNamespace(status="PASS", issues=()),
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.repository.check_repository",
        lambda *_args, **_kwargs: SimpleNamespace(status="PASS", issues=()),
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.governance_lint.lint",
        lambda *_args, **_kwargs: SimpleNamespace(status="PASS", issues=()),
    )
    monkeypatch.setattr(native_validation, "require_cli_profile", lambda *_args: None)

    result = validate(
        root,
        root / "build/native/fixture-validation",
        "fake-kicad-cli",
        Path("projects/fixture/project.json"),
    )

    assert "drc_rule_compilation" in result.checks, {
        name: (check.status, check.error) for name, check in result.checks.items()
    }
    check = result.checks["drc_rule_compilation"]
    assert result.status == expected_status
    assert check.status == expected_status
    assert check.findings == int(emit_sentinel)
    assert check.source_hashes[rules_relative] == source_hashes[rules_relative]
    if not emit_sentinel:
        assert "terminal sentinel rule" in (check.error or "")
