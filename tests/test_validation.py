"""Test the checker itself; these unit tests do not stand in for KiCad execution."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbOnlyValidationContract,
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
)
from kicad_tooling.hwrepo.native_report_parsing import (
    check_netlist_contract,
    read_netlist_bytes,
)
from kicad_tooling.validate import (
    check_netlist,
    check_report,
    hashes,
    read_netlist,
    validate,
)
from tests.validation_test_support import ROOT, JsonObject, ValidationFixture


class ValidationTests(ValidationFixture):
    def test_erc_clean(self) -> None:
        data: JsonObject = {"kicad_version": "10.0.0", "sheets": [{"violations": []}]}
        self.assertEqual(check_report(self.report(data), "erc"), 0)

    def test_erc_all_findings_count(self) -> None:
        data: JsonObject = {
            "kicad_version": "10.0.0",
            "sheets": [{"violations": [{"severity": "warning"}, {"excluded": True}]}],
        }
        self.assertEqual(check_report(self.report(data), "erc"), 2)

    def test_incomplete_reports_rejected(self) -> None:
        for data in (
            {},
            [],
            {"kicad_version": "10.0.0"},
            {"kicad_version": "10.0.0", "sheets": []},
        ):
            with self.subTest(data=data), self.assertRaises((ValueError, TypeError)):
                check_report(self.report(data), "erc")

    def test_drc_clean_requires_parity(self) -> None:
        data: JsonObject = {
            "kicad_version": "10.0.0",
            "violations": [],
            "unconnected_items": [],
            "schematic_parity": [],
        }
        self.assertEqual(check_report(self.report(data), "drc"), 0)
        del data["schematic_parity"]
        with self.assertRaises((TypeError, ValueError)):
            check_report(self.report(data), "drc")

    def test_drc_counts_every_category(self) -> None:
        data: JsonObject = {
            "kicad_version": "10.0.0",
            "violations": [{}],
            "unconnected_items": [{}],
            "schematic_parity": [{}],
        }
        self.assertEqual(check_report(self.report(data), "drc"), 3)

    def test_pcb_only_drc_has_no_schematic_parity_requirement(self) -> None:
        config = ProjectConfig(
            schema_version="1",
            kind=ProjectKind.PCB_ONLY,
            assurance_profile="development",
            not_for_manufacture=True,
            project_id="legacy-layout",
            component_identity=ComponentIdentity(required=False, part_ids=()),
            toolchain_id="kicad-10.0.0",
            kicad_version="10.0.0",
            image="example.invalid/kicad@sha256:" + "a" * 64,
            project="projects/legacy-layout/kicad/legacy-layout.kicad_pro",
            source_roots=("projects/legacy-layout/kicad",),
            required_inputs=(
                "projects/legacy-layout/kicad/legacy-layout.kicad_pro",
                "projects/legacy-layout/kicad/legacy-layout.kicad_pcb",
            ),
            validation=PcbOnlyValidationContract(
                kind=ProjectKind.PCB_ONLY,
                expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
            ),
        )
        data: JsonObject = {
            "$schema": "https://schemas.kicad.org/drc.v1.json",
            "kicad_version": "10.0.0",
            "included_severities": ["error", "warning", "exclusion"],
            "ignored_checks": [],
            "violations": [],
            "unconnected_items": [],
        }
        self.assertEqual(check_report(self.report(data), "drc", config), 0)

    def test_empty_netlist_cannot_pass(self) -> None:
        path: Path = self.root / "netlist.xml"
        path.write_text("<export><components/><nets/></export>")
        config = load_config(ROOT, ROOT / "examples/projects/controller/project.json")
        self.assertIsInstance(config.validation, PcbValidationContract)
        with self.assertRaises(ValueError):
            check_netlist(path, config.validation)

    def test_unfinished_import_contract_never_passes_an_empty_export(self) -> None:
        path = self.root / "empty.xml"
        path.write_text("<export><components/><nets/></export>")
        contract = PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        )
        with self.assertRaisesRegex(ValueError, "Complete the component"):
            check_netlist(path, contract)

    def test_empty_contract_names_numbered_returns_from_synthetic_export(self) -> None:
        path = self.root / "split-returns.xml"
        path.write_text(
            '<export><components><comp ref="J1"><value>Test</value></comp>'
            '<comp ref="J2"><value>Test</value></comp></components><nets>'
            '<net name="0V CTRL 1"><node ref="J1" pin="7"/></net>'
            '<net name="0V CTRL 2"><node ref="J2" pin="7"/></net>'
            "</nets></export>",
            encoding="utf-8",
        )
        contract = PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        )
        with self.assertRaisesRegex(ValueError, "0V CTRL 1/0V CTRL 2"):
            check_netlist(path, contract)

    def test_empty_contract_names_repeated_unconnected_connector_power_pin(self) -> None:
        path = self.root / "missing-power.xml"
        path.write_text(
            '<export><components><comp ref="J1"><value>Synthetic port</value>'
            '<libsource lib="Synthetic" part="Port"/><units><unit name="A"><pins>'
            '<pin num="1"/></pins></unit></units></comp>'
            '<comp ref="J2"><value>Synthetic port</value>'
            '<libsource lib="Synthetic" part="Port"/><units><unit name="A"><pins>'
            '<pin num="1"/></pins></unit></units></comp></components>'
            '<libparts><libpart lib="Synthetic" part="Port"><pins>'
            '<pin num="1" name="PWR" type="passive"/></pins></libpart></libparts>'
            '<nets><net name="+5V"><node ref="J1" pin="1"/></net></nets></export>',
            encoding="utf-8",
        )
        contract = PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        )
        with self.assertRaisesRegex(ValueError, "Similar connector pin functions.*PWR"):
            check_netlist(path, contract)

    def test_realistic_net_names_and_missing_footprints_parse_and_connection_changes_fail(
        self,
    ) -> None:
        path = self.root / "native.xml"
        source = (
            '<export><components><comp ref="J1"><value>USB</value></comp></components>'
            '<nets><net name="/+3.3V"><node ref="J1" pin="1"/></net>'
            '<net name="/channel/D+[0]"><node ref="J1" pin="3"/></net></nets></export>'
        )
        path.write_text(source)
        observed = read_netlist(path)
        self.assertIn("channel/D+[0]", observed.nets)
        self.assertEqual(observed.components["J1"].footprint, "")
        contract = PcbValidationContract(
            kind=ProjectKind.PCB,
            components=observed.components,
            nets=observed.nets,
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        )
        self.assertEqual(check_netlist(path, contract), observed)
        self.assertEqual(read_netlist_bytes(source.encode("utf-8")), observed)
        self.assertEqual(check_netlist_contract(observed, contract), observed)
        path.write_text(source.replace('pin="3"', 'pin="2"'))
        with self.assertRaisesRegex(ValueError, "channel/D"):
            check_netlist(path, contract)

    def test_native_lane_rejects_nonportable_dependency_before_running_kicad(self) -> None:
        self.fixture()
        board = self.root / "examples/projects/controller/kicad/controller.kicad_pcb"
        board.write_text(board.read_text() + '\n(model "/missing/machine-local.step")\n')
        result = check_all(
            self.root, self.root / "blocked-native", "intentionally-absent-kicad", ["controller"]
        )
        self.assertEqual(result.status, "FAIL")
        self.assertEqual(result.projects, ())
        self.assertIn("machine-local dependency", " ".join(result.repository.issues))

    def test_fixture_inventory_matches(self) -> None:
        config = load_config(ROOT, ROOT / "examples/projects/controller/project.json")
        self.assertEqual(set(hashes(ROOT, config.source_roots)), set(config.required_inputs))

    def test_missing_tool_is_failure(self) -> None:
        self.fixture()
        result = validate(self.root, self.root / "out", "intentionally-absent-kicad")
        self.assertEqual(result.status, "FAIL")
        self.assertIn("missing", result.checks["preflight"].error or "")

    def test_missing_dependency_is_failure(self) -> None:
        self.fixture()
        (self.root / "examples/projects/controller/kicad/Pilot.kicad_sym").unlink()
        result = validate(self.root, self.root / "out", "intentionally-absent-kicad")
        self.assertEqual(result.status, "FAIL")
        self.assertIn("Pilot.kicad_sym", result.checks["preflight"].error or "")

    def test_unknown_board_is_failure(self) -> None:
        self.fixture()
        (self.root / "examples/projects/controller/kicad/extra.kicad_pcb").write_text("unknown")
        result = validate(self.root, self.root / "out", "intentionally-absent-kicad")
        self.assertEqual(result.status, "FAIL")
        self.assertIn("extra.kicad_pcb", result.checks["preflight"].error or "")

    def test_no_overwriting_retained_evidence(self) -> None:
        self.fixture()
        (self.root / "out").mkdir()
        with self.assertRaises(FileExistsError):
            validate(self.root, self.root / "out", "intentionally-absent-kicad")

    def test_source_hash_detects_mutation(self) -> None:
        self.fixture()
        before = hashes(self.root, self.config.source_roots)
        (self.root / "examples/projects/controller/kicad/controller.kicad_pro").write_text("{}")
        self.assertNotEqual(before, hashes(self.root, self.config.source_roots))

    def test_all_project_check_reports_missing_tool(self) -> None:
        self.fixture()
        result = check_all(self.root, self.root / "all-out", "intentionally-absent-kicad")
        self.assertEqual(result.status, "FAIL")
        self.assertEqual(result.governance.status, "PASS")
        self.assertIn("controller", {project.id for project in result.projects})
        self.assertEqual(result.projects[0].status, "FAIL")

    def test_declared_shared_library_root_is_hashed(self) -> None:
        self.fixture()
        library: Path = self.root / "libraries/shared"
        library.mkdir(parents=True)
        source: Path = library / "Example.kicad_sym"
        source.write_text("(kicad_symbol_lib (version 20231120) (generator test))")
        scoped = hashes(self.root, ["examples/projects", "libraries/shared"])
        self.assertIn("libraries/shared/Example.kicad_sym", scoped)
        self.assertNotEqual(hashes(self.root, self.config.source_roots), scoped)
