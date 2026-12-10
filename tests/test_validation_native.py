"""Test the checker itself; these unit tests do not stand in for KiCad execution."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
from pathlib import Path
from unittest.mock import patch

from kicad_tooling.hwrepo import native_project_validation as native_validation
from kicad_tooling.hwrepo.models import (
    CommandEvidence,
    ComponentIdentity,
    PcbValidationContract,
    ProjectKind,
)
from kicad_tooling.hwrepo.native_netlist_evidence_models import NativeNetlistCapture
from kicad_tooling.hwrepo.netlist_identity_models import NetlistIdentityReport
from kicad_tooling.hwrepo.scaffold import new_project
from kicad_tooling.validate import (
    validate,
)
from tests.validation_test_support import ROOT, JsonObject, ValidationFixture


class ValidationNativeTests(ValidationFixture):
    def test_native_pcb_exports_netlist_for_empty_contract_and_names_return_review(self) -> None:
        self.fixture()
        self.assertIsInstance(self.config.validation, PcbValidationContract)
        config = self.config.model_copy(
            update={
                "validation": self.config.validation.model_copy(
                    update={"components": {}, "nets": {}}
                ),
                "component_identity": ComponentIdentity(required=False, part_ids=()),
                "electrical": None,
            }
        )
        self.write_project_configuration(config)
        calls: list[str] = []

        def run_kicad(
            argv: tuple[str, ...], _cwd: Path, output: Path, name: str
        ) -> CommandEvidence:
            calls.append(name)
            if name in {"erc", "drc"}:
                report: JsonObject = {
                    "$schema": f"https://schemas.kicad.org/{name}.v1.json",
                    "kicad_version": config.kicad_version,
                    "included_severities": ["error", "warning", "exclusion"],
                    "ignored_checks": [
                        {"key": key}
                        for key in getattr(config.validation.expected_ignored_checks, name)
                    ],
                }
                if name == "erc":
                    report["sheets"] = [{"violations": []}]
                else:
                    report.update(
                        {"violations": [], "unconnected_items": [], "schematic_parity": []}
                    )
                (output / f"{name}.json").write_text(json.dumps(report), encoding="utf-8")
            elif name == "schematic_svg":
                directory = output / "schematic"
                directory.mkdir()
                (directory / "sheet.svg").write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
                )
            elif name == "pcb_svg":
                (output / "pcb.svg").write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
                )
            elif name == "netlist":
                (output / "netlist.xml").write_text(
                    '<export><components><comp ref="J1"><value>Test</value></comp>'
                    '<comp ref="J2"><value>Test</value></comp></components><nets>'
                    '<net name="0V CTRL 1"><node ref="J1" pin="7"/></net>'
                    '<net name="0V CTRL 2"><node ref="J2" pin="7"/></net>'
                    "</nets></export>",
                    encoding="utf-8",
                )
            return CommandEvidence(
                argv=argv,
                started_utc="2026-01-01T00:00:00+00:00",
                returncode=0,
                stdout=f"{config.kicad_version}\n" if name == "version" else "",
            )

        with (
            patch.object(native_validation, "cli_executable", return_value="fake-kicad-cli"),
            patch.object(native_validation, "execute", side_effect=run_kicad),
        ):
            result = validate(
                self.root,
                self.root / "empty-contract-native",
                "fake-kicad-cli",
                Path("examples/projects/controller/project.json"),
            )
        self.assertIn("netlist", calls)
        self.assertEqual(result.status, "FAIL")
        self.assertIn("0V CTRL 1/0V CTRL 2", result.checks["netlist"].error or "")

    def test_native_validation_uses_escaped_bom_cells(self) -> None:
        self.fixture()
        self.assertIsInstance(self.config.validation, PcbValidationContract)
        components = dict(self.config.validation.components)
        components["R1"] = components["R1"].model_copy(
            update={"value": "=1+1", "footprint": " @unsafe"}
        )
        config = self.config.model_copy(
            update={
                "validation": self.config.validation.model_copy(update={"components": components}),
            }
        )
        self.write_project_configuration(config)

        def run_kicad(
            argv: tuple[str, ...], _cwd: Path, output: Path, name: str
        ) -> CommandEvidence:
            if name in {"erc", "drc"}:
                report: JsonObject = {
                    "$schema": f"https://schemas.kicad.org/{name}.v1.json",
                    "kicad_version": config.kicad_version,
                    "included_severities": ["error", "warning", "exclusion"],
                    "ignored_checks": [
                        {"key": key}
                        for key in getattr(config.validation.expected_ignored_checks, name)
                    ],
                }
                if name == "erc":
                    report["sheets"] = [{"violations": []}]
                else:
                    report.update(
                        {
                            "violations": [],
                            "unconnected_items": [],
                            "schematic_parity": [],
                        }
                    )
                (output / f"{name}.json").write_text(json.dumps(report), encoding="utf-8")
            elif name == "schematic_svg":
                directory = output / "schematic"
                directory.mkdir()
                (directory / "sheet.svg").write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
                )
            elif name == "pcb_svg":
                (output / "pcb.svg").write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
                )
            elif name == "netlist":
                (output / "netlist.xml").write_text("<export/>", encoding="utf-8")
            return CommandEvidence(
                argv=argv,
                started_utc="2026-01-01T00:00:00+00:00",
                returncode=0,
                stdout=f"{config.kicad_version}\n" if name == "version" else "",
            )

        output = self.root / "native-review"
        with (
            patch.object(native_validation, "cli_executable", return_value="fake-kicad-cli"),
            patch.object(native_validation, "execute", side_effect=run_kicad),
            patch.object(native_validation, "check_netlist_contract"),
            patch(
                "kicad_tooling.hwrepo.product_netlist_identity.check_project_netlist_capture",
                return_value=NetlistIdentityReport(status="PASS"),
            ),
        ):
            result = validate(
                self.root,
                output,
                "fake-kicad-cli",
                Path("examples/projects/controller/project.json"),
            )
        self.assertEqual(result.status, "PASS", result.checks)
        with (output / "bom.csv").open(newline="", encoding="utf-8") as stream:
            rows = {row["Reference"]: row for row in csv.DictReader(stream)}
        self.assertEqual(rows["R1"]["Value"], "'=1+1")
        self.assertEqual(rows["R1"]["Footprint"], "' @unsafe")

        mutated_output = self.root / "native-review-mutated"

        def change_netlist_after_identity(
            _root: Path,
            _project_id: str,
            capture: NativeNetlistCapture,
            **_kwargs,
        ) -> NetlistIdentityReport:
            capture.path.write_text(
                '<export><components><comp ref="R9"/></components></export>',
                encoding="utf-8",
            )
            return NetlistIdentityReport(status="PASS")

        with (
            patch.object(native_validation, "cli_executable", return_value="fake-kicad-cli"),
            patch.object(native_validation, "execute", side_effect=run_kicad),
            patch.object(native_validation, "check_netlist_contract"),
            patch(
                "kicad_tooling.hwrepo.product_netlist_identity.check_project_netlist_capture",
                side_effect=change_netlist_after_identity,
            ),
        ):
            changed = validate(
                self.root,
                mutated_output,
                "fake-kicad-cli",
                Path("examples/projects/controller/project.json"),
            )

        self.assertEqual(changed.status, "FAIL")
        self.assertEqual(changed.checks["netlist"].status, "FAIL")
        self.assertIsNone(changed.checks["netlist"].identity_status)
        self.assertIn(
            "changed after its source-bound checks", changed.checks["netlist"].error or ""
        )
        self.assertEqual(
            changed.artifacts_sha256["netlist.xml"],
            hashlib.sha256((mutated_output / "netlist.xml").read_bytes()).hexdigest(),
        )

    def test_pcb_only_native_lane_runs_board_checks_without_schematic_commands(self) -> None:
        self.fixture()
        for name in (
            "templates/pcb-only-project-config.example.json",
            "templates/project-tests/pcb_only.json",
        ):
            destination = self.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, destination)
        created = new_project(self.root, "legacy-layout", ProjectKind.PCB_ONLY, "kicad-10.0.5")
        self.assertEqual(created.status, "PASS", created.issues)
        island = self.root / "projects/legacy-layout/kicad"
        (island / "legacy-layout.kicad_pro").write_text("{}", encoding="utf-8")
        (island / "legacy-layout.kicad_pcb").write_text("(kicad_pcb)", encoding="utf-8")
        commands: list[tuple[str, ...]] = []

        def run_kicad(
            argv: tuple[str, ...], _cwd: Path, output: Path, name: str
        ) -> CommandEvidence:
            commands.append(argv)
            if name == "version":
                return CommandEvidence(
                    argv=argv,
                    started_utc="2026-01-01T00:00:00+00:00",
                    returncode=0,
                    stdout="10.0.5\n",
                )
            if name == "drc":
                (output / "drc.json").write_text(
                    json.dumps(
                        {
                            "$schema": "https://schemas.kicad.org/drc.v1.json",
                            "kicad_version": "10.0.5",
                            "included_severities": ["error", "warning", "exclusion"],
                            "ignored_checks": [],
                            "violations": [],
                            "unconnected_items": [],
                        }
                    ),
                    encoding="utf-8",
                )
            elif name == "pcb_svg":
                (output / "pcb.svg").write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
                )
            else:
                raise AssertionError(f"Unexpected KiCad command: {name}")
            return CommandEvidence(
                argv=argv,
                started_utc="2026-01-01T00:00:00+00:00",
                returncode=0,
            )

        with (
            patch.object(native_validation, "cli_executable", return_value="fake-kicad-cli"),
            patch.object(native_validation, "execute", side_effect=run_kicad),
        ):
            result = validate(
                self.root,
                self.root / "pcb-only-native",
                "fake-kicad-cli",
                Path("projects/legacy-layout/project.json"),
            )
        self.assertEqual(result.status, "PASS", result.checks)
        self.assertEqual(
            set(result.checks),
            {
                "governance",
                "repository",
                "product_policy",
                "source_scope",
                "project_configuration_sources",
                "toolchain",
                "drc",
                "pcb_svg",
                "repository_source_capture",
                "source_unchanged",
            },
        )
        calls = "\n".join(" ".join(command[1:]) for command in commands)
        self.assertIn("pcb drc", calls)
        self.assertIn("pcb export svg", calls)
        self.assertNotIn("sch ", calls)
