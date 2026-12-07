"""Digest-pinned native acceptance for via-drill and SMD-pad overlap evidence."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_pcb_geometry_capture import capture_pcb_geometry_source
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.pcb_via_pad import pcb_via_pad_overlap_candidates
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-via-pad-overlap"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.via_pad_overlap_review"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_fault_and_control_are_source_bound(tmp_path: Path, version: str) -> None:
    findings: dict[str, tuple[tuple[str, str, str], ...]] = {}
    for case in ("fault", "control"):
        root, _ = synthetic_design_lint_project(
            tmp_path / f"{version}-{case}",
            DesignLintPolicy(),
            kicad_version=version,
            image=PINNED_NATIVE_KICAD_IMAGES[version],
            board_source=(FIXTURES / f"{case}.kicad_pcb").read_text(encoding="utf-8"),
        )
        config = selected_config(root, "controller")
        assert config.kicad_version == version
        source_hashes = hash_project_sources(root, config.source_roots)
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=config.project_id,
            project_kind=config.kind,
            source_hashes=source_hashes,
            netlist_sha256="a" * 64,
        )
        repetitions = []
        for run in ("first", "repeat"):
            evidence = capture_pcb_geometry_source(
                root,
                config,
                coach,
                root / "build" / "design-lint" / f"via-pad-{case}-{run}",
            )
            assert evidence.snapshot.schema_version == "24"
            assert evidence.snapshot.board_sha256 == evidence.board_sha256
            candidates = pcb_via_pad_overlap_candidates(evidence, coach.netlist_sha256 or "")
            repetitions.append(
                tuple(
                    (
                        item.subject,
                        item.evidence.get("layer", ("",))[0],
                        item.evidence.get("via_id", ("",))[0],
                    )
                    for item in candidates
                )
            )
        assert repetitions[0] == repetitions[1]
        findings[case] = repetitions[0]

    assert len(findings["fault"]) == 1
    assert findings["fault"][0][0].startswith("J1.1 via ")
    assert findings["fault"][0][1] == "F.Cu"
    assert findings["control"] == ()
