"""Reviewed source selection is explicit, source-bound and transactionally reversible."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    CommandEvidence,
    ComponentIdentity,
    PartCadBinding,
    PartPickerReport,
    PartRecord,
    PartsCatalog,
    PartSelectionAssignment,
    PartSelectionMap,
    PartStatus,
    ProjectConfig,
    ProjectManifest,
    PurchasingPreferences,
)
from kicad_tooling.hwrepo.part_picker import create_picker
from kicad_tooling.hwrepo.part_selection_sources import capture_part_cad_source_snapshot
from kicad_tooling.hwrepo.parts_workflow import new_receipt
from tests.support import reference_root

NETLIST = """<export><components>
<comp ref="R1"><value>1k</value><footprint>Pilot:R_Test</footprint></comp>
<comp ref="R2"><value>2k</value><footprint>Pilot:R_Test</footprint></comp>
</components><nets/></export>"""


class PickerRunner:
    selected_runner = "local"

    def version(self, root: Path, config: ProjectConfig) -> CommandEvidence:
        return CommandEvidence(
            argv=("test-kicad-cli",),
            started_utc="2026-09-24T00:00:00+00:00",
            returncode=0,
            stdout=config.kicad_version + "\n",
        )

    def export(self, root: Path, config: ProjectConfig, output: Path) -> CommandEvidence:
        output.write_text(NETLIST, encoding="utf-8")
        return CommandEvidence(
            argv=("test-kicad-cli",), started_utc="2026-09-24T00:00:00+00:00", returncode=0
        )


class PartPickerFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="part-picker-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "source"
        shutil.copytree(reference_root(), self.root, ignore=shutil.ignore_patterns(".git"))
        self.project_id = "controller"
        self.island = self.root / "examples/projects/controller"
        self.manifest_path = self.island / "project.json"
        self.schematic = self.island / "kicad/controller.kicad_sch"
        self.board = self.island / "kicad/controller.kicad_pcb"
        self.preferences = self.island / "docs/purchasing.json"
        self.model = self.island / "kicad/test-only.step"
        self.model.write_text(
            "TEST-ONLY GEOMETRY PLACEHOLDER; never a reviewed real model\n", encoding="utf-8"
        )
        member = self.island / "kicad/Pilot.pretty/R_Test.kicad_mod"
        member.write_text(
            member.read_text().rstrip()[:-1]
            + ' (model "${KIPRJMOD}/test-only.step" (offset (xyz 1.25 0 0.5)) '
            "(scale (xyz 1 1 1)) (rotate (xyz 0 0 90)))\n)\n"
        )
        manifest = read_model(self.manifest_path, ProjectManifest)
        write_model(
            self.manifest_path,
            manifest.model_copy(
                update={
                    "required_inputs": (*manifest.required_inputs, "kicad/test-only.step"),
                }
            ),
        )
        self.catalog_path = self.root / "catalog/parts.json"
        self.part = PartRecord(
            id="test-r1",
            revision="A",
            description="TEST-ONLY purchasing fixture",
            part_class="resistor",
            unit="each",
            manufacturer="Vishay",
            mpn="MRS25000C1001FCT00",
            datasheet_url="https://example.invalid/test-only",
            lifecycle="active",
            status=PartStatus.APPROVED,
            cad=PartCadBinding(
                symbol_id="Pilot:R",
                value="1k",
                footprint="Pilot:R_Test",
                model=self.model.relative_to(self.root).as_posix(),
                digikey_sku="541-TEST-ND",
            ),
        )
        self.set_parts(self.part)

    def set_parts(self, *parts: PartRecord) -> None:
        write_model(self.catalog_path, PartsCatalog(schema_version="1", parts=parts))

    def receipt(self) -> Path:
        return new_receipt(self.root, self.project_id, None)

    def _preconditions(self):
        return capture_part_cad_source_snapshot(self.root, self.project_id).preconditions

    def picker(self) -> PartPickerReport:
        return create_picker(self.root, self.project_id, self.receipt(), PickerRunner())

    def draft(self, report: PartPickerReport | None = None) -> Path:
        report = self.picker() if report is None else report
        self.assertEqual(report.status, "READY", report.issues)
        assert report.selection_template is not None
        spec = report.selection_template.model_copy(
            update={
                "assignments": (PartSelectionAssignment(reference="R1", part_id=self.part.id),),
            }
        )
        path = self.root / "build/selected.json"
        path.write_text(spec.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return path

    def replacement_draft(self, shared_old_part: bool) -> Path:

        source = self.schematic.read_text()
        references = ("R1", "R2") if shared_old_part else ("R1",)
        for reference in references:
            source = source.replace(
                f'(property "Reference" "{reference}"',
                '(property "PART_ID" "old-part" (at 0 0 0) (effects (font (size 1 1)) hide))\n'
                + f'    (property "Reference" "{reference}"',
            )
        self.schematic.write_text(source, encoding="utf-8")
        old = self.part.model_copy(update={"id": "old-part", "mpn": "OLD-PART-123", "cad": None})
        unrelated = self.part.model_copy(
            update={"id": "unrelated", "mpn": "UNRELATED-123", "cad": None}
        )
        self.set_parts(self.part, old, unrelated)
        manifest = read_model(self.manifest_path, ProjectManifest)
        write_model(
            self.manifest_path,
            manifest.model_copy(
                update={
                    "component_identity": ComponentIdentity(
                        required=True, part_ids=("old-part", "unrelated")
                    ),
                }
            ),
        )
        write_model(
            self.preferences,
            PurchasingPreferences(
                boards=8,
                spare_percent=15,
                spare_minimum=4,
                digikey_skus={"old-part": "OLD-ND", "unrelated": "UNRELATED-ND"},
            ),
        )
        spec = PartSelectionMap(
            project_id=self.project_id,
            preconditions=self._preconditions(),
            assignments=(PartSelectionAssignment(reference="R1", part_id="test-r1"),),
        )
        selected = self.root / "build/replacement.json"
        selected.parent.mkdir(parents=True, exist_ok=True)
        selected.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
        return selected
