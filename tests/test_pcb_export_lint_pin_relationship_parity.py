"""CLI/MCP parity for source-authored PCB pin-relationship export review."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.project_models import ProjectManifest
from tests.pcb_export_lint_native_support import direct_return_domain, refresh_release_artifact_hash
from tests.pcb_export_lint_support import (
    commit_synthetic_checkout,
    declare_synthetic_release_settings,
    declare_synthetic_return_requirements,
    install_synthetic_electrical_receipt,
    install_synthetic_release_receipt,
    run_pcb_export_lint_cli,
    run_pcb_export_lint_mcp,
)
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
]


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
@pytest.mark.parametrize(
    ("mode", "fault", "expected_status"),
    (("review", False, "PASS"), ("review", True, "REVIEW"), ("block", True, "FAIL")),
)
def test_authored_pin_relationship_fault_and_control_match_cli_mcp(
    tmp_path: Path,
    mode: str,
    fault: bool,
    expected_status: str,
) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.export_pin_relationship",
                mode=mode,
                reason="Synthetic project explicitly reviews exact PCB pin relationships",
            ),
        )
    )
    root, _ = synthetic_design_lint_project(tmp_path, policy)
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    declare_synthetic_release_settings(root)
    contract = declare_synthetic_return_requirements(
        root,
        (
            direct_return_domain(
                "synthetic-return",
                ("J1.1", "J2.1"),
                basis="Synthetic baseline return requirement",
            ),
        ),
    )
    pin_connectivity = PinConnectivityAnalysis(
        basis="Synthetic independently reviewed board pin relationships",
        rules=(
            PinRelationshipRule(
                id="separate-data-contacts",
                basis="These two board contacts carry different data nets",
                topology="separate_nets",
                pins=("J1.1", "J3.1"),
            ),
            PinRelationshipRule(
                id="assigned-connector-contacts",
                basis="Each reviewed connector contact has one assigned board net",
                topology="assigned",
                pins=("J5.1", "J6.1"),
            ),
        ),
    )
    requirements_path = root / "projects/controller/tests/electrical.json"
    write_model(
        requirements_path, contract.model_copy(update={"pin_connectivity": pin_connectivity})
    )
    commit_synthetic_checkout(root)
    settings = read_model(
        root / "projects/controller/project.json",
        ProjectManifest,
    ).release_exports
    export_receipt = install_synthetic_release_receipt(root, settings, fault=False)
    electrical_contract = read_model(requirements_path, ElectricalAnalysisContract)
    electrical_receipt = install_synthetic_electrical_receipt(root, electrical_contract)

    if fault:
        d356_path = export_receipt.parent / "fabrication/board.d356"
        content = d356_path.read_bytes()
        old = b"327RETURN_B         J3"
        new = b"327RETURN_A         J3"
        assert content.count(old) == 1
        d356_path.write_bytes(content.replace(old, new))
        refresh_release_artifact_hash(export_receipt, "fabrication/board.d356")

    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()
    exit_code, cli = run_pcb_export_lint_cli(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    mcp = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)

    assert cli == mcp
    assert cli.status == expected_status, cli.issues
    assert exit_code == (1 if expected_status in {"REVIEW", "FAIL"} else 0)
    if fault:
        finding = next(
            item for item in cli.findings if item.rule_id == "pcb.export_pin_relationship"
        )
        assert finding.mode == mode
        assert finding.disposition == "OPEN"
        assert "J3.1" in finding.evidence["contacts"]


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
def test_enabled_pin_relationship_review_blocks_without_authored_relationship_coverage(
    tmp_path: Path,
) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.export_pin_relationship",
                mode="review",
                reason="Synthetic project asks for explicit pin-relationship evidence",
            ),
        )
    )
    root, _ = synthetic_design_lint_project(tmp_path, policy)
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    settings = declare_synthetic_release_settings(root)
    contract = declare_synthetic_return_requirements(
        root,
        (
            direct_return_domain(
                "synthetic-return",
                ("J1.1", "J2.1"),
                basis="Synthetic baseline return requirement",
            ),
        ),
    )
    commit_synthetic_checkout(root)
    export_receipt = install_synthetic_release_receipt(root, settings, fault=False)
    electrical_receipt = install_synthetic_electrical_receipt(root, contract)
    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()

    exit_code, cli = run_pcb_export_lint_cli(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    mcp = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)

    assert cli == mcp
    assert cli.status == "BLOCKED"
    assert exit_code == 2
    assert "requires at least one authored" in cli.issues[0]


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
def test_pin_relationship_rule_still_checks_direct_return_when_return_rule_is_off(
    tmp_path: Path,
) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.export_pin_relationship",
                mode="review",
                reason="Synthetic project reviews its authored common pin assignment",
            ),
        )
    )
    root, _ = synthetic_design_lint_project(tmp_path, policy)
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    settings = declare_synthetic_release_settings(root)
    contract = declare_synthetic_return_requirements(
        root,
        (
            direct_return_domain(
                "synthetic-return",
                ("J1.1", "J2.1"),
                basis="Synthetic baseline direct return requirement",
            ),
        ),
    )
    relationship = PinConnectivityAnalysis(
        basis="Synthetic independently authored common-net requirement",
        rules=(
            PinRelationshipRule(
                id="shared-return-pins",
                basis="These two connector returns share RETURN_A",
                topology="common_net",
                pins=("J1.1", "J2.1"),
                net="RETURN_A",
            ),
        ),
    )
    requirements_path = root / "projects/controller/tests/electrical.json"
    write_model(requirements_path, contract.model_copy(update={"pin_connectivity": relationship}))
    commit_synthetic_checkout(root)
    export_receipt = install_synthetic_release_receipt(root, settings, fault=False)
    electrical_receipt = install_synthetic_electrical_receipt(
        root,
        read_model(requirements_path, ElectricalAnalysisContract),
    )
    d356_path = export_receipt.parent / "fabrication/board.d356"
    lines = d356_path.read_text(encoding="ascii").splitlines()
    matching_indexes = [
        index
        for index, line in enumerate(lines)
        if line.startswith("327") and line[20:26].strip() == "J2"
    ]
    assert len(matching_indexes) == 1
    del lines[matching_indexes[0]]
    d356_path.write_text("\n".join(lines) + "\n", encoding="ascii")
    refresh_release_artifact_hash(export_receipt, "fabrication/board.d356")
    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()

    exit_code, cli = run_pcb_export_lint_cli(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    mcp = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)

    assert cli == mcp
    assert cli.status == "REVIEW"
    assert exit_code == 1
    assert cli.rule_modes["pcb.export_return_domain"] == "off"
    finding = next(item for item in cli.findings if item.rule_id == "pcb.export_pin_relationship")
    assert finding.evidence["contacts"] == ("J2.1",)
    assert "IPC-D-356 contact is absent" in finding.message


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
def test_unconnected_pin_relationship_fault_matches_cli_mcp(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.export_pin_relationship",
                mode="review",
                reason="Synthetic project reviews its authored unconnected-pin requirement",
            ),
        )
    )
    root, _ = synthetic_design_lint_project(tmp_path, policy)
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    declare_synthetic_release_settings(root)
    contract = declare_synthetic_return_requirements(
        root,
        (
            direct_return_domain(
                "synthetic-return",
                ("J1.1", "J2.1"),
                basis="Synthetic baseline return requirement",
            ),
        ),
    )
    pin_connectivity = PinConnectivityAnalysis(
        basis="Synthetic independently reviewed unconnected-pin relationship",
        rules=(
            PinRelationshipRule(
                id="reserved-contact-unused",
                basis="J5.1 is intentionally left unconnected in this assembly",
                topology="unconnected",
                pins=("J5.1",),
            ),
        ),
    )
    requirements_path = root / "projects/controller/tests/electrical.json"
    write_model(
        requirements_path, contract.model_copy(update={"pin_connectivity": pin_connectivity})
    )
    commit_synthetic_checkout(root)
    settings = read_model(
        root / "projects/controller/project.json",
        ProjectManifest,
    ).release_exports
    export_receipt = install_synthetic_release_receipt(root, settings, fault=False)
    electrical_contract = read_model(requirements_path, ElectricalAnalysisContract)
    electrical_receipt = install_synthetic_electrical_receipt(root, electrical_contract)
    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()

    exit_code, cli = run_pcb_export_lint_cli(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    mcp = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)

    assert cli == mcp
    assert cli.status == "REVIEW"
    assert exit_code == 1
    finding = next(item for item in cli.findings if item.rule_id == "pcb.export_pin_relationship")
    assert finding.evidence["contacts"] == ("J5.1",)
    assert "expects no assigned net" in finding.message
