"""Mutation tests for product policy. Synthetic fixtures are not engineering proof."""

from __future__ import annotations

import copy
import csv
import hashlib
import json
from unittest.mock import patch

from kicad_tooling.hwrepo import product_validation
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.exports import purchasing_bom
from kicad_tooling.hwrepo.generation import (
    bom_rows,
    csv_bytes,
    drift,
    electrical_view,
    expected_outputs,
    generate,
    harness_schedule,
    harness_schedule_csv_bytes,
)
from kicad_tooling.hwrepo.models import (
    LibrariesCatalog,
    PartsCatalog,
    ProductRecord,
    ProjectManifest,
    ReleaseManifest,
    ReleasePoliciesCatalog,
    TemplateContract,
)
from kicad_tooling.hwrepo.product import (
    check,
    check_harness_interface_contract,
    check_system_wiring_contract,
    load_repository,
)
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_selection,
)
from kicad_tooling.lint_registry import lint
from tests.product_test_support import ProductFixture


class ProductTests(ProductFixture):
    def test_valid_training_product(self):
        self.assertEqual(self.codes(), set())
        result = check(self.root)
        self.assertEqual(result.status, "PASS")
        self.assertFalse(result.build_authorized)
        self.assertTrue(result.open_items[self.product.id])

    def test_system_wiring_contract_requires_complete_typed_coverage(self):
        config = load_config(
            self.root, self.root / "examples/projects/status-indicator-wiring/project.json"
        )
        check_system_wiring_contract(self.root, config)
        bad = config.model_copy(
            update={
                "validation": config.validation.model_copy(update={"harness_ids": ("H-MISSING",)})
            }
        )
        with self.assertRaisesRegex(ValueError, "harness coverage"):
            check_system_wiring_contract(self.root, bad)

    def test_harness_interface_contract_and_schedule_are_typed(self):
        config = load_config(
            self.root,
            self.root / "examples/projects/status-indicator-harness-interface/project.json",
        )
        check_harness_interface_contract(self.root, config)
        schedule = harness_schedule(self.product, self.product.variants[0])
        self.assertEqual(schedule.rows[0].harness_id, "H-STATUS")
        self.assertEqual(schedule.rows[0].electrical_connection_ids, ("C-RETURN", "C-SIGNAL"))
        self.assertIn(b"conductor_area_mm2", harness_schedule_csv_bytes(schedule))
        bad = config.model_copy(
            update={
                "validation": config.validation.model_copy(
                    update={"connection_ids": ("C-STATUS-ROLE",)}
                )
            }
        )
        with self.assertRaisesRegex(ValueError, "conductor coverage"):
            check_harness_interface_contract(self.root, bad)

    def test_product_view_checks_reuse_the_captured_project_configuration(self):
        cases = (
            (
                "status-indicator-wiring",
                check_system_wiring_contract,
            ),
            (
                "status-indicator-harness-interface",
                check_harness_interface_contract,
            ),
        )
        for project_id, check_view in cases:
            with self.subTest(project_id=project_id):
                selection = capture_project_configuration_selection(self.root, (project_id,))
                sources = selection.project(project_id)
                self.assertIsNotNone(sources)
                assert sources is not None
                with patch.object(
                    product_validation,
                    "load_config",
                    side_effect=AssertionError("product view reopened project configuration"),
                ):
                    check_view(
                        self.root,
                        sources.config,
                        project_configuration_selection=selection,
                    )

    def test_strict_schema_rejects_unknown_fields_types_and_versions(self):
        for key, value in (
            ("schema_version", "2"),
            ("revision", 2),
            ("maturity", "uncontrolled"),
            ("invented_field", True),
        ):
            with self.subTest(key=key):
                data = {**self.data, key: value}
                self.assertIn("SCHEMA", self.codes(data))
        for quantity in (True, 0, -1, 1.5, "2"):
            with self.subTest(quantity=quantity):
                self.data["assemblies"][0]["members"][0]["quantity"] = quantity
                self.assertIn("SCHEMA", self.codes())

    def test_json_duplicate_keys_and_nonfinite_numbers_fail(self):
        for text in ('{"id":1,"id":2}', '{"value":NaN}', '{"value":Infinity}'):
            with self.subTest(text=text):
                path = self.temp / "bad.json"
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_model(path, ProductRecord)

    def test_unknown_part(self):
        self.data["assemblies"][1]["members"][0]["item"] = "missing-part"
        self.assertIn("PART_REF", self.codes())

    def test_duplicate_assembly_and_case_collision(self):
        duplicate = copy.deepcopy(self.data["assemblies"][0])
        duplicate["id"] = duplicate["id"].upper()
        self.data["assemblies"].append(duplicate)
        self.assertIn("DUPLICATE_ID", self.codes())

    def test_duplicate_instance(self):
        self.data["assemblies"][0]["members"].append(
            copy.deepcopy(self.data["assemblies"][0]["members"][0])
        )
        self.assertIn("DUPLICATE_INSTANCE", self.codes())

    def test_cycle_even_when_unreachable(self):
        self.data["assemblies"].append(
            {
                "id": "unreachable",
                "revision": "A",
                "kind": "built",
                "members": [{"ref": "SELF", "item": "unreachable", "quantity": 1}],
            }
        )
        self.assertIn("ASSEMBLY_GRAPH", self.codes())

    def test_missing_root(self):
        self.data["root_assembly"] = "missing"
        self.assertIn("ASSEMBLY_REF", self.codes())

    def test_purchased_assembly_cannot_double_count_children(self):
        self.data["assemblies"][3]["members"] = [
            {"ref": "EXTRA", "item": "training-generic-cable", "quantity": 1}
        ]
        self.assertIn("PURCHASED_ASSEMBLY", self.codes())

    def test_part_revision_and_units_required(self):
        cable = self.parts["training-generic-cable"].model_copy(update={"revision": ""})
        self.assertIn(
            "PART_METADATA",
            self.codes(parts={**self.parts, cable.id: cable}),
        )

    def test_missing_endpoint(self):
        self.data["connections"][0]["to"] = "missing"
        self.assertIn("ENDPOINT_REF", self.codes())

    def test_nonexistent_kicad_pin(self):
        self.data["terminals"][0]["pin"] = "999"
        self.assertIn("KICAD_TERMINAL", self.codes())

    def test_interface_terminal_and_harness_binding_fail_closed(self):
        self.data["terminals"][0]["interface_pin"] = "UNKNOWN"
        self.assertIn("INTERFACE_PIN", self.codes())
        self.data["terminals"][0]["interface_pin"] = "D13"
        self.data["terminals"][0].pop("interface_id")
        self.assertIn("INTERFACE_BINDING", self.codes())
        self.data["terminals"][0]["interface_id"] = "iface-arduino-uno-r3-d13-status-v1"
        self.data["terminals"][0].pop("interface_pin")
        self.data["terminals"][1].pop("interface_id")
        self.data["terminals"][1].pop("interface_pin")
        self.assertIn("HARNESS_INTERFACE", self.codes())

    def test_duplicate_terminal_pair(self):
        terminal = {**self.data["terminals"][0], "id": "alias"}
        self.data["terminals"].append(terminal)
        self.assertIn("DUPLICATE_TERMINAL", self.codes())

    def test_nonunique_physical_occurrence(self):
        self.data["assemblies"][0]["members"][0]["quantity"] = 2
        self.assertIn("TERMINAL_REF", self.codes())

    def test_exclusive_terminal_double_allocation(self):
        self.data["connections"].append({**self.data["connections"][0], "id": "extra-wire"})
        self.assertIn("TERMINAL_ALLOCATION", self.codes())

    def test_electrical_relation_cannot_use_mechanical_endpoint(self):
        self.data["connections"][0]["to"] = "T-ENC-MOUNT"
        self.assertIn("RELATION_KIND", self.codes())

    def test_functional_relation_never_exported_as_continuity(self):
        product = self.model()
        view = electrical_view(product, product.variants[0])
        self.assertEqual([row.id for row in view.connections], ["C-RETURN", "C-SIGNAL"])
        self.data["connections"][2]["harness"] = "H-STATUS"
        self.assertIn("HARNESS_REF", self.codes())

    def test_excluded_instance_cannot_have_active_connection(self):
        self.data["variants"][0]["exclude"] = ["UNO"]
        self.assertIn("VARIANT_ENDPOINT", self.codes())

    def test_unknown_variant_and_exclusion(self):
        self.data["variants"][0]["exclude"] = ["missing"]
        self.data["connections"][0]["variants"] = ["missing"]
        self.assertIn("VARIANT_REF", self.codes())

    def test_verified_requires_scoped_test_evidence(self):
        for assurance in ("verified", "observed", "manufacturer_documented"):
            with self.subTest(assurance=assurance):
                self.data["connections"][0]["assurance"] = assurance
                self.assertIn("ASSURANCE_EVIDENCE", self.codes())

    def test_evidence_type_scope_and_hash(self):
        root = self.stage()
        evidence_path = root / "docs/unit-test-evidence.txt"
        evidence_path.write_text("SYNTHETIC UNIT TEST ONLY\n", encoding="utf-8")
        claim = self.data["connections"][0]
        claim.update(assurance="verified", evidence=["EV-TEST"])
        evidence = {
            "id": "EV-TEST",
            "kind": "test_report",
            "path": "docs/unit-test-evidence.txt",
            "sha256": hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
            "claims": [claim["id"]],
        }
        self.data["evidence"] = [evidence]
        self.assertEqual(self.codes(root=root), set())
        evidence["kind"] = "design_note"
        self.assertIn("ASSURANCE_EVIDENCE", self.codes(root=root))
        evidence["kind"] = "test_report"
        evidence["claims"] = ["C-RETURN"]
        self.assertIn("EVIDENCE_REF", self.codes(root=root))
        evidence["claims"] = [claim["id"]]
        evidence_path.write_text("changed", encoding="utf-8")
        self.assertIn("EVIDENCE_HASH", self.codes(root=root))

    def test_missing_harness_and_instance(self):
        self.data["connections"][0]["harness"] = "missing"
        self.data["harnesses"][0]["instance"] = "missing"
        self.assertTrue({"HARNESS_REF", "HARNESS_INSTANCE"}.issubset(self.codes()))

    def test_excluded_harness(self):
        self.data["variants"][0]["exclude"] = ["CABLE"]
        self.assertIn("VARIANT_HARNESS", self.codes())

    def test_units_and_positive_harness_measurements(self):
        self.data["mechanical"][0]["units"] = "inch"
        self.data["harnesses"][0]["length_mm"] = 0
        self.assertIn("SCHEMA", self.codes())

    def test_missing_mechanical_drawing_and_instance(self):
        self.data["mechanical"][0]["drawing"] = "docs/missing.step"
        self.data["mechanical"][0]["instances"] = ["missing"]
        self.assertTrue({"MECHANICAL_DRAWING", "MECHANICAL_INSTANCE"}.issubset(self.codes()))

    def test_release_cannot_be_authorized_by_training_pass(self):
        result = check(self.root, release=True)
        self.assertEqual(result.status, "FAIL")
        self.assertIn("RELEASE_NOT_IMPLEMENTED", {row.code for row in result.issues})

    def test_bom_purchased_built_phantom_and_variant(self):
        product = self.model()
        standard = {row.part_id: row for row in bom_rows(product, self.parts, product.variants[0])}
        uno = {row.part_id: row for row in bom_rows(product, self.parts, product.variants[1])}
        self.assertEqual(standard["training-generic-led-red-5mm"].quantity, 2)
        self.assertEqual(uno["training-generic-led-red-5mm"].quantity, 1)
        self.assertEqual(standard["training-generic-cable"].quantity, 1)
        self.assertNotIn("training-status-system", standard)
        self.assertNotIn("training-uno-indicator", standard)
        self.assertEqual(sum(row.quantity for row in standard.values()), 8)

    def test_nested_quantities_multiply(self):
        self.data["assemblies"][0]["members"][0]["quantity"] = 3
        product = self.model()
        rows = {row.part_id: row for row in bom_rows(product, self.parts, product.variants[0])}
        self.assertEqual(rows["training-generic-led-red-5mm"].quantity, 4)

    def test_bom_order_is_deterministic(self):
        product = self.model()
        before = csv_bytes(bom_rows(product, self.parts, product.variants[0]))
        self.data["assemblies"].reverse()
        for assembly in self.data["assemblies"]:
            assembly["members"].reverse()
        product = self.model()
        self.assertEqual(before, csv_bytes(bom_rows(product, self.parts, product.variants[0])))

    def test_bom_escapes_spreadsheet_formulas(self):
        cable = self.parts["training-generic-cable"].model_copy(
            update={"manufacturer": "=supplier", "mpn": "+1+1"}
        )
        product = self.model()
        content = csv_bytes(bom_rows(product, {**self.parts, cable.id: cable}, product.variants[0]))
        row = next(csv.DictReader(content.decode(encoding="utf-8").splitlines()))
        cable_row = next(
            item
            for item in csv.DictReader(content.decode(encoding="utf-8").splitlines())
            if item["part_id"] == cable.id
        )
        self.assertIn("part_id", row)
        self.assertEqual(cable_row["manufacturer"], "'=supplier")
        self.assertEqual(cable_row["mpn"], "'+1+1")

    def test_purchasing_bom_escapes_catalog_and_native_text_fields(self):
        root = self.stage()
        catalog_path = root / "catalog/parts.json"
        catalog = read_model(catalog_path, PartsCatalog)
        part = catalog.parts[0].model_copy(
            update={"manufacturer": "=supplier", "mpn": "+part-number"}
        )
        write_model(catalog_path, catalog.model_copy(update={"parts": (part, *catalog.parts[1:])}))
        native = root / "native-bom.csv"
        native.write_text(
            "Reference,Value,Footprint,PartID,DNP\n@R1,-value,=footprint," + part.id + ",DNP\n",
            encoding="utf-8",
        )
        output = root / "purchasing-bom.csv"
        purchasing_bom(root, native, output)
        with output.open(newline="", encoding="utf-8") as stream:
            row = next(csv.DictReader(stream))
        for column in ("Reference", "Value", "Footprint", "Manufacturer", "MPN"):
            self.assertTrue(row[column].startswith("'"), column)

    def test_stale_and_missing_generated_outputs(self):
        root = self.stage()
        generate(root)
        self.assertEqual(drift(root), ())
        target = root / "examples/products/status-indicator-system/build/STANDARD.bom.csv"
        target.write_text("stale", encoding="utf-8")
        self.assertTrue(any("STANDARD.bom.csv" in issue for issue in drift(root)))
        (target.parent / "OLD.bom.csv").write_text("old", encoding="utf-8")
        self.assertTrue(any("STALE_OUTPUT" in issue for issue in drift(root)))

    def test_published_schema_matches_implementation(self):
        outputs = expected_outputs(self.root)
        for name, model in (
            ("product-v1", ProductRecord),
            ("project-manifest-v1", ProjectManifest),
            ("release-manifest-v1", ReleaseManifest),
            ("release-policies-v1", ReleasePoliciesCatalog),
            ("template-contract-v1", TemplateContract),
        ):
            with self.subTest(schema=name):
                self.assertEqual(
                    json.loads(outputs[f"schemas/{name}.schema.json"]), model.model_json_schema()
                )

    def test_unregistered_product_discovered(self):
        root = self.stage()
        (root / "examples/products/forgotten").mkdir()
        (root / "examples/products/forgotten/product.json").write_text("{}", encoding="utf-8")
        self.assertIn("PRODUCT_DISCOVERY", {issue.code for issue in load_repository(root).issues})

    def test_project_scope_checks_only_products_that_declare_the_project(self):
        controller = check(self.root, selected_project_ids=("controller",))
        status_led = check(self.root, selected_project_ids=("arduino-uno-status-led",))
        self.assertEqual(controller.products, ())
        self.assertEqual(status_led.products, ("status-indicator-system",))

    def test_full_product_check_rejects_an_incorrect_project_index(self):
        root = self.stage()
        index_path = root / "catalog/products.json"
        index = json.loads(index_path.read_text(encoding="utf-8"))
        index["products"][0]["project_ids"] = ["controller"]
        index_path.write_text(json.dumps(index), encoding="utf-8")
        self.assertIn("PRODUCT_PROJECTS", {issue.code for issue in check(root).issues})

    def test_selected_discovery_checks_its_island_and_full_discovers_unrelated_files(self):
        root = self.stage()
        (root / "examples/projects/forgotten.kicad_pro").write_text("{}", encoding="utf-8")
        self.assertTrue(any("project discovery" in issue for issue in lint(root).issues))
        self.assertFalse(
            any("project discovery" in issue for issue in lint(root, ["controller"]).issues)
        )
        (root / "examples/projects/controller/kicad/forgotten.kicad_pro").write_text(
            "{}",
            encoding="utf-8",
        )
        self.assertTrue(
            any("project discovery" in issue for issue in lint(root, ["controller"]).issues)
        )

    def test_selected_lint_retains_global_catalog_path_safety(self):
        root = self.stage()
        path = root / "catalog/libraries.json"
        catalog = read_model(path, LibrariesCatalog)
        bad = catalog.libraries[0].model_copy(update={"provenance_path": "../outside.md"})
        write_model(path, catalog.model_copy(update={"libraries": (bad,)}))
        issues = lint(root, ["controller"]).issues
        self.assertTrue(any("unsafe provenance" in issue for issue in issues), issues)
