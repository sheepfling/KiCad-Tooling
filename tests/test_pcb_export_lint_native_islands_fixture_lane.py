"""Exact-image native source control plus copied-Gerber island fault."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.evidence import capture_source_state, digest, require_source_state_capture
from tests.pcb_export_lint_native_support import (
    PINNED_NATIVE_IMAGE_CASES,
    capture_native_release_export,
    direct_return_domain,
    inspect_both_surfaces,
    prepare_native_project,
    refresh_release_artifact_hash,
)
from tests.pcb_export_lint_support import install_synthetic_electrical_receipt

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]

RULE_ID = "pcb.export_uncontacted_copper"
FINDING_CODE = "pcb.export_connectivity.uncontacted_copper"
NO_D356_RULE_ID = "pcb.export_copper_no_d356_contact"
NO_D356_FINDING_CODE = "pcb.export_connectivity.no_d356_contact"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_export_island_and_no_contact_reviews_match_cli_mcp(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, electrical_contract, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "native-copper-anchor",
                ("J1.1", "J2.1"),
                basis="Synthetic direct return requirement authored before native export",
            ),
        ),
        additional_rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project explicitly enables the exported-copper heuristic",
            ),
            DesignLintRuleOverride(
                rule_id=NO_D356_RULE_ID,
                mode="review",
                reason="Synthetic project explicitly enables missing-contact review",
            ),
        ),
        kicad_version=version,
        image=image,
    )
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Native island fixture must start from committed synthetic source",
    )
    assert source.clean and source.commit is not None
    export_receipt, release_report = capture_native_release_export(root, image=image)
    assert release_report.status == "PASS", release_report.issues
    assert release_report.commands["version"].stdout.strip() == version
    electrical_receipt = install_synthetic_electrical_receipt(
        root,
        electrical_contract,
        capture_native=True,
    )
    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()

    control_code, cli_control, mcp_control = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert control_code == 0
    assert cli_control == mcp_control
    assert cli_control.status == "PASS", cli_control.issues

    gerber_relative = "fabrication/controller-F_Cu.gbr"
    gerber_path = export_receipt.parent / gerber_relative
    board = root / "projects/controller/kicad/controller.kicad_pcb"
    board_sha256 = digest(board)
    contents = gerber_path.read_text(encoding="ascii")
    end = "M02*"
    island = "%TO.N,RETURN_A*%\nD13*\nX40000000Y-30000000D02*\nX41000000Y-30000000D01*\n%TD*%\nM02*"
    assert contents.count(end) == 1
    no_contact_island = (
        "%TO.N,UNREFERENCED*%\nD13*\nX50000000Y-30000000D02*\nX51000000Y-30000000D01*\n%TD*%\nM02*"
    )
    mutated = contents.replace(end, island, 1)
    assert mutated.count(end) == 1
    gerber_path.write_text(mutated.replace(end, no_contact_island, 1), encoding="ascii")
    refresh_release_artifact_hash(export_receipt, gerber_relative)

    fault_code, cli_fault, mcp_fault = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert fault_code == 1
    assert cli_fault == mcp_fault
    assert cli_fault.status == "REVIEW"
    assert cli_fault.topology is not None
    findings = tuple(item for item in cli_fault.topology.findings if item.code == FINDING_CODE)
    assert len(findings) == 1
    assert findings[0].nets == ("RETURN_A",)
    assert findings[0].layers == ("F.Cu",)
    no_contact_findings = tuple(
        item for item in cli_fault.topology.findings if item.code == NO_D356_FINDING_CODE
    )
    assert len(no_contact_findings) == 1
    assert no_contact_findings[0].nets == ("UNREFERENCED",)
    assert digest(gerber_path) in no_contact_findings[0].evidence_sha256
    assert any(item.rule_id == NO_D356_RULE_ID for item in cli_fault.findings)
    gerber_binding = next(
        item
        for item in cli_fault.source_bindings
        if item.role == "copper_gerber" and item.layer == "F.Cu"
    )
    assert gerber_binding.sha256 == digest(gerber_path)
    assert digest(board) == board_sha256
    assert (
        require_source_state_capture(
            capture_source_state(root),
            purpose="Copied Gerber mutation must retain its committed board identity",
        )
        == source
    )
