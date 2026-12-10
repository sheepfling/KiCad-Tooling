"""Reviewed source selection is explicit, source-bound and transactionally reversible."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import (
    PartSelectionMap,
    ProjectManifest,
    PurchasingPreferences,
)
from kicad_tooling.hwrepo.part_cad import read_cad_components
from kicad_tooling.hwrepo.part_picker import selection
from tests.part_picker_test_support import PartPickerFixture

NETLIST = """<export><components>
<comp ref="R1"><value>1k</value><footprint>Pilot:R_Test</footprint></comp>
<comp ref="R2"><value>2k</value><footprint>Pilot:R_Test</footprint></comp>
</components><nets/></export>"""


class PartPickerReplacementTests(PartPickerFixture):
    def test_excluded_reference_still_preserves_its_part_declaration(self) -> None:
        selected = self.replacement_draft(shared_old_part=True)
        source = self.schematic.read_text()
        # R2 is the second top-level symbol; keep its explicit old PART_ID even when DNP.
        position = source.index('(property "Reference" "R2"')
        prefix = source[:position]
        marker = prefix.rfind("(dnp no)")
        self.schematic.write_text(
            source[:marker] + source[marker:].replace("(dnp no)", "(dnp yes)", 1), encoding="utf-8"
        )

        spec = read_model(selected, PartSelectionMap)
        selected.write_text(
            spec.model_copy(update={"preconditions": self._preconditions()}).model_dump_json(),
            encoding="utf-8",
        )
        preview = selection(self.root, self.project_id, selected, self.receipt())
        self.assertEqual(preview.status, "PLAN", preview.issues)
        manifest_edit = next(
            edit
            for edit in preview.edits
            if edit.path == self.manifest_path.relative_to(self.root).as_posix()
        )
        self.assertIn(
            "old-part",
            ProjectManifest.model_validate_json(manifest_edit.after).component_identity.part_ids,
        )

    def test_replacing_last_use_retires_only_its_manifest_id_and_supplier_override(self) -> None:
        selected = self.replacement_draft(shared_old_part=False)
        contract = self.island / "tests/contract.json"
        contract_before = contract.read_bytes()
        preview = selection(self.root, self.project_id, selected, self.receipt())
        self.assertEqual(preview.status, "PLAN", preview.issues)
        self.assertIn("Review independent engineering requirements", " ".join(preview.issues))
        assert preview.locked_map is not None
        result = selection(
            self.root, self.project_id, Path(preview.locked_map), self.receipt(), apply=True
        )
        self.assertEqual(result.status, "APPLIED", result.issues)
        manifest = read_model(self.manifest_path, ProjectManifest)
        self.assertEqual(manifest.component_identity.part_ids, ("test-r1", "unrelated"))
        self.assertTrue(manifest.component_identity.required)
        prefs = read_model(self.preferences, PurchasingPreferences)
        self.assertEqual(
            prefs.digikey_skus, {"test-r1": "541-TEST-ND", "unrelated": "UNRELATED-ND"}
        )
        self.assertEqual((prefs.boards, prefs.spare_percent, prefs.spare_minimum), (8, 15, 4))
        self.assertEqual(contract.read_bytes(), contract_before)

    def test_replacing_one_shared_use_preserves_old_id_and_supplier_for_unchanged_reference(
        self,
    ) -> None:
        selected = self.replacement_draft(shared_old_part=True)
        preview = selection(self.root, self.project_id, selected, self.receipt())
        self.assertEqual(preview.status, "PLAN", preview.issues)
        assert preview.locked_map is not None
        result = selection(
            self.root, self.project_id, Path(preview.locked_map), self.receipt(), apply=True
        )
        self.assertEqual(result.status, "APPLIED", result.issues)
        manifest = read_model(self.manifest_path, ProjectManifest)
        self.assertEqual(manifest.component_identity.part_ids, ("old-part", "test-r1", "unrelated"))
        prefs = read_model(self.preferences, PurchasingPreferences)
        self.assertEqual(prefs.digikey_skus["old-part"], "OLD-ND")
        self.assertEqual(prefs.digikey_skus["unrelated"], "UNRELATED-ND")
        self.assertEqual(read_cad_components(self.root, self.project_id)[1].part_id, "old-part")
