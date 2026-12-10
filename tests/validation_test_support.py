"""Shared checkout setup for deterministic validation tests."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.models import ProjectConfig, ProjectManifest, ProjectTestContract
from tests.support import commit_test_baseline, ignore_local, initialize_git

ROOT: Path = Path()
JsonScalar = str | int | float | bool | None
JsonValue = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]
JsonObject = dict[str, JsonValue]


class ValidationFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root: Path = Path(self.temp.name)
        self.config = load_config(ROOT, ROOT / "examples/projects/controller/project.json")

    def report(self, data: JsonValue) -> Path:
        path: Path = self.root / "report.json"
        path.write_text(json.dumps(data))
        return path

    def fixture(self) -> None:
        for directory in (
            "catalog",
            "examples",
            "docs",
        ):
            shutil.copytree(
                ROOT / directory,
                self.root / directory,
                ignore=lambda source, names: ignore_local(str(Path(source).resolve()), names),
            )
        (self.root / "projects").mkdir()
        initialize_git(self.root)
        commit_test_baseline(self.root)

    def write_project_configuration(self, config: ProjectConfig) -> None:
        manifest_path = self.root / "examples/projects/controller/project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(update={"component_identity": config.component_identity}),
        )
        contract_path = manifest_path.parent / manifest.checks
        contract = read_model(contract_path, ProjectTestContract)
        write_model(
            contract_path,
            contract.model_copy(
                update={"validation": config.validation, "electrical": config.electrical}
            ),
        )
