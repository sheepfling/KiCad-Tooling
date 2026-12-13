"""Emit source-bound copper reviews from retained synthetic Gerber fixtures."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from kicad_tooling.ci_hosted_fabrication_copper_support import review_copper_outputs
from kicad_tooling.ci_hosted_fabrication_copper_zone_holes import review_zone_hole_exports
from kicad_tooling.hwrepo.evidence import digest

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review"
_OUTPUT_PREFIX = "FABRICATION_COPPER_HASHSEED_REPORTS="


def test_emit_fabrication_copper_zone_hole_reports(tmp_path: Path) -> None:
    """Run output-only zone mutations against the retained KiCad 10.0.5 exports."""
    first_output = tmp_path / "first"
    first_output.mkdir()
    shutil.copytree(_FIXTURES / "zone-hole", first_output / "zone-hole")
    shutil.copytree(_FIXTURES / "zone-multiple-holes", first_output / "multiple-zone-holes")
    faults = tmp_path / "faults"
    faults.mkdir()

    evidence = review_zone_hole_exports(first_output, faults, "10.0.5")
    roundrect = _FIXTURES / "roundrect-pad"
    roundrect_gerbers = tuple(sorted(roundrect.glob("*.gbr")))
    roundrect_control = review_copper_outputs(roundrect_gerbers, roundrect / "board.d356", "10.0.5")
    rotated_rect = _FIXTURES / "rotated-rect-pad"
    rotated_rect_gerbers = tuple(sorted(rotated_rect.glob("*.gbr")))
    rotated_rect_control = review_copper_outputs(
        rotated_rect_gerbers, rotated_rect / "board.d356", "10.0.5"
    )
    payload = {
        "hash_marker": hash("kicad-tooling-hash-seed-probe"),
        "hash_randomization": 1,
        "reports": {
            "single_control": evidence.single_control.model_dump(mode="json"),
            "multiple_control": evidence.multiple_control.model_dump(mode="json"),
            "single_filled": evidence.single_fault.model_dump(mode="json"),
            "multiple_filled": evidence.multiple_fault.model_dump(mode="json"),
            "signal_cutout_removed": evidence.multiple_signal_cutout_removed_fault.model_dump(
                mode="json"
            ),
            "signal_b_cutout_removed": evidence.multiple_signal_b_cutout_removed_fault.model_dump(
                mode="json"
            ),
            "roundrect_control": roundrect_control.model_dump(mode="json"),
            "rotated_rect_control": rotated_rect_control.model_dump(mode="json"),
        },
        "single_artifact_hashes": evidence.single_artifact_hashes,
        "multiple_artifact_hashes": evidence.multiple_artifact_hashes,
        "roundrect_artifact_hashes": {
            path.name: digest(path) for path in (*roundrect_gerbers, roundrect / "board.d356")
        },
        "rotated_rect_artifact_hashes": {
            path.name: digest(path)
            for path in (*rotated_rect_gerbers, rotated_rect / "board.d356")
        },
    }
    print(_OUTPUT_PREFIX + json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
