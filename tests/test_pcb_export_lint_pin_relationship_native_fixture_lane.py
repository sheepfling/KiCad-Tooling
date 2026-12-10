"""Pinned KiCad export coverage for authored PCB pin relationships."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from tests.pcb_export_lint_native_support import (
    PINNED_NATIVE_IMAGE_CASES,
    capture_native_release_export,
    direct_return_domain,
    inspect_both_surfaces,
    prepare_native_project,
    refresh_release_artifact_hash,
)
from tests.pcb_export_lint_support import (
    install_synthetic_electrical_receipt,
)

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

RULE_ID = "pcb.export_pin_relationship"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_native_pin_relationship_export_fault_and_control_cli_mcp(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    relationship = PinConnectivityAnalysis(
        basis="Synthetic independently approved board pin relationships",
        rules=(
            PinRelationshipRule(
                id="return-contacts-common",
                basis="J5.1 and J6.1 are approved common return contacts",
                topology="common_net",
                pins=("J5.1", "J6.1"),
                net="RETURN_B",
            ),
            PinRelationshipRule(
                id="return-contact-assigned",
                basis="J2.1 has one assigned PCB and fabrication net",
                topology="assigned",
                pins=("J2.1",),
            ),
            PinRelationshipRule(
                id="data-contacts-separate",
                basis="J1.1 and J3.1 are distinct contacts",
                topology="separate_nets",
                pins=("J1.1", "J3.1"),
            ),
            PinRelationshipRule(
                id="reserved-contact-unconnected",
                basis="J7.1 is intentionally unconnected in this synthetic assembly",
                topology="unconnected",
                pins=("J7.1",),
            ),
        ),
    )
    root, requirements, settings = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "native-baseline-return",
                ("J1.1", "J2.1"),
                basis="Synthetic native export return control",
            ),
        ),
        pcb_source=(
            Path(__file__)
            .parent.joinpath("fixtures/pcb-gerber-topology/synthetic-unconnected.kicad_pcb")
            .read_bytes()
        ),
        additional_rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic native lane enables exact PCB pin relationship review",
            ),
        ),
        pin_relationships=relationship,
        kicad_version=version,
        image=image,
    )
    assert settings.supplier_formats == ("ipcd356",)

    export_receipt, release_report = capture_native_release_export(root, image=image)
    assert release_report.status == "PASS", release_report.issues
    electrical_receipt = install_synthetic_electrical_receipt(
        root,
        requirements,
        capture_native=True,
    )
    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()
    control_code, control_cli, control_mcp = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert control_cli == control_mcp
    assert control_code == 0, control_cli.issues
    assert control_cli.status == "PASS", control_cli.issues
    assert not any(item.rule_id == RULE_ID for item in control_cli.findings)
    assert control_cli.topology is not None
    assert control_cli.topology.kicad_version == version

    d356_path = export_receipt.parent / "fabrication/board.d356"
    lines = d356_path.read_text(encoding="ascii").splitlines()
    assert sum(line.startswith("327N/C") and line[20:26].strip() == "J7" for line in lines) == 1
    intact_lines = list(lines)
    matching_indexes = [
        index
        for index, line in enumerate(lines)
        if line.startswith("327") and line[20:26].strip() == "J3"
    ]
    assert len(matching_indexes) == 1
    index = matching_indexes[0]
    lines[index] = f"327{'RETURN_A':<17}{lines[index][20:]}"
    d356_path.write_text("\n".join(lines) + "\n", encoding="ascii")
    refresh_release_artifact_hash(export_receipt, "fabrication/board.d356")

    fault_code, fault_cli, fault_mcp = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert fault_cli == fault_mcp
    assert fault_code == 1
    assert fault_cli.status == "REVIEW"
    finding = next(item for item in fault_cli.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert "J3.1" in finding.evidence["contacts"]

    d356_path.write_text(
        "\n".join(
            f"327{'RETURN_A':<17}{line[20:]}"
            if line.startswith("327N/C") and line[20:26].strip() == "J7"
            else line
            for line in intact_lines
        )
        + "\n",
        encoding="ascii",
    )
    refresh_release_artifact_hash(export_receipt, "fabrication/board.d356")

    unconnected_code, unconnected_cli, unconnected_mcp = inspect_both_surfaces(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    assert unconnected_cli == unconnected_mcp
    assert unconnected_code == 1
    assert unconnected_cli.status == "REVIEW"
    unconnected_finding = next(item for item in unconnected_cli.findings if item.rule_id == RULE_ID)
    assert unconnected_finding.evidence["contacts"] == ("J7.1",)
    assert "IPC-D-356 contact is present on net 'RETURN_A'" in unconnected_finding.message
