"""CLI/MCP parity for incomplete exported copper and drill evidence."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_review_models import PcbGerberX2ReviewReport
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
)
from tests.pcb_export_lint_native_support import refresh_release_artifact_hash
from tests.pcb_export_lint_support import (
    FIXTURE_ROOT,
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
    pytest.mark.slow,
]

CURVED_REGION_FIXTURE = (
    Path(__file__).parent / "fixtures" / "pcb-export-connectivity" / "curved-region-x2-net.gtl"
)
NO_D356_RULE_ID = "pcb.export_copper_no_d356_contact"


def _slotted_drill(tmp_path: Path) -> Path:
    source = (FIXTURE_ROOT / "synthetic-PTH.drl").read_text(encoding="ascii")
    marker = "M30\n"
    if source.count(marker) != 1:
        raise AssertionError("Synthetic drill control has an unexpected terminator")
    routed_slot = "M15\nG00X32.0Y-20.0\nG01X34.0Y-20.0\nM16\n"
    result = tmp_path / "fault-PTH-routed-slot.drl"
    result.write_text(source.replace(marker, routed_slot + marker), encoding="ascii")
    return result


def _curved_region_bridge(tmp_path: Path) -> Path:
    baseline_path = CURVED_REGION_FIXTURE.parent / "nettie-baseline-fcu.gtl"
    baseline = baseline_path.read_text(encoding="ascii")
    region_source = CURVED_REGION_FIXTURE.read_text(encoding="ascii")
    region_block = region_source.split("%TO.N,REGION_NET*%", 1)[1].split("M02*", 1)[0]
    region_block = region_block.replace("X10000000Y00000000D02*", "X10000000Y-8000000D02*", 1)
    region_block = region_block.replace(
        "G03X00000000Y10000000I-10000000J00000000D01*",
        "G02X18000000Y-8000000I4000000J00000000D01*",
        1,
    )
    region_block = region_block.replace("X10000000Y00000000D01*", "X10000000Y-8000000D01*", 1)
    if "D02*" not in region_block or "G02X18000000Y-8000000" not in region_block:
        raise AssertionError("Synthetic region bridge coordinates were not fully rewritten")
    bridge_export = tmp_path / "curved-region-cross-net-bridge.gtl"
    region_artifact = baseline.replace(
        "M02*\n",
        f"%TO.N,RETURN_A*%{region_block}%TD*%\nM02*\n",
        1,
    )
    bridge_export.write_text(region_artifact, encoding="ascii")
    return bridge_export


def _negative_file_polarity(gerber: Path) -> None:
    source = gerber.read_bytes()
    positive = b"%TF.FilePolarity,Positive*%"
    if source.count(positive) != 1:
        raise AssertionError("Synthetic Gerber has an unexpected file-polarity declaration")
    gerber.write_bytes(source.replace(positive, b"%TF.FilePolarity,Negative*%", 1))


def _receipts(
    tmp_path: Path,
    *,
    include_no_d356_rule: bool = False,
) -> tuple[Path, Path]:
    rules = (
        DesignLintRuleOverride(
            rule_id="pcb.export_plated_span",
            mode="review",
            reason="Synthetic project enables exported plated-span verification",
        ),
        DesignLintRuleOverride(
            rule_id="pcb.export_copper_open",
            mode="review",
            reason="Synthetic project enables exported copper connectivity verification",
        ),
        DesignLintRuleOverride(
            rule_id="pcb.export_copper_short",
            mode="review",
            reason="Synthetic project enables exported copper overlap verification",
        ),
    )
    if include_no_d356_rule:
        rules = (
            *rules,
            DesignLintRuleOverride(
                rule_id=NO_D356_RULE_ID,
                mode="review",
                reason="Synthetic project explicitly enables D356 contact-inventory review",
            ),
        )
    policy = DesignLintPolicy(rules=rules)
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        pcb_source=(FIXTURE_ROOT / "synthetic.kicad_pcb").read_bytes(),
    )
    (root / ".gitignore").write_text("build/\n*.kicad_prl\n", encoding="utf-8")
    domain = PcbReturnDomainRequirement(
        id="synthetic-return-control",
        basis="Synthetic direct return requirement for report fixture validity",
        topology="direct",
        endpoints=tuple(
            PcbReturnEndpointRequirement(
                pad=pad,
                net="RETURN_A",
                footprint="Synthetic:ReturnContact",
            )
            for pad in ("J1.1", "J2.1")
        ),
    )
    settings = declare_synthetic_release_settings(root)
    electrical = declare_synthetic_return_requirements(root, (domain,))
    commit_synthetic_checkout(root)
    return (
        install_synthetic_release_receipt(root, settings, fault=False),
        install_synthetic_electrical_receipt(root, electrical),
    )


def _surface_reports(
    tmp_path: Path,
    root: Path,
    export_receipt: Path,
    electrical_receipt: Path,
) -> tuple[int, PcbGerberX2ReviewReport, PcbGerberX2ReviewReport]:
    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()
    exit_code, cli = run_pcb_export_lint_cli(
        tmp_path,
        root,
        export_relative,
        electrical_relative,
    )
    mcp = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)
    return exit_code, cli, mcp


@pytest.mark.parametrize(
    ("fault_kind", "expected_issue"),
    (
        pytest.param(
            "routed-slot",
            "Slotted plated drills are unsupported",
            id="routed-plated-slot",
        ),
        pytest.param(
            "curved-region",
            "no unique net attribute",
            id="curved-region-missing-net-identity",
        ),
        pytest.param(
            "negative-file-polarity",
            "must be explicitly positive",
            id="negative-gerber-file-polarity",
        ),
    ),
)
@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
def test_incomplete_export_evidence_changes_matching_cli_mcp_control_from_pass_to_blocked(
    tmp_path: Path,
    fault_kind: str,
    expected_issue: str,
) -> None:
    root = tmp_path / "repository"
    export_receipt, electrical_receipt = _receipts(tmp_path)
    control_exit, control_cli, control_mcp = _surface_reports(
        tmp_path,
        root,
        export_receipt,
        electrical_receipt,
    )

    assert control_cli == control_mcp
    assert control_exit == 0
    assert control_cli.status == "PASS", control_cli.issues

    if fault_kind == "routed-slot":
        artifact_path = "fabrication/controller-PTH.drl"
        fault_source = _slotted_drill(tmp_path)
    elif fault_kind == "curved-region":
        artifact_path = "fabrication/controller-F_Cu.gbr"
        curved_region_without_net = tmp_path / "curved-region-no-net.gtl"
        region_text = CURVED_REGION_FIXTURE.read_text(encoding="ascii")
        curved_region_without_net.write_text(
            region_text.replace("%TO.N,REGION_NET*%", "", 1),
            encoding="ascii",
        )
        fault_source = curved_region_without_net
    else:
        artifact_path = "fabrication/controller-F_Cu.gbr"
        fault_source = None
    copied_artifact = export_receipt.parent / artifact_path
    if fault_source is None:
        _negative_file_polarity(copied_artifact)
    else:
        copied_artifact.write_bytes(fault_source.read_bytes())
    refresh_release_artifact_hash(export_receipt, artifact_path)
    fault_exit, fault_cli, fault_mcp = _surface_reports(
        tmp_path,
        root,
        export_receipt,
        electrical_receipt,
    )

    assert fault_cli == fault_mcp
    assert fault_exit == 2
    assert fault_cli.status == "BLOCKED"
    assert fault_cli.topology is None
    assert not any(
        item.rule_id
        in {
            "pcb.export_plated_span",
            "pcb.export_copper_open",
            "pcb.export_copper_short",
        }
        for item in fault_cli.findings
    )
    assert any(expected_issue in issue for issue in fault_cli.issues)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
def test_attributed_curved_region_flows_through_cli_and_mcp_as_review(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repository"
    export_receipt, electrical_receipt = _receipts(tmp_path)
    control_exit, control_cli, control_mcp = _surface_reports(
        tmp_path,
        root,
        export_receipt,
        electrical_receipt,
    )
    assert control_cli == control_mcp
    assert control_exit == 0
    assert control_cli.status == "PASS", control_cli.issues

    artifact_path = "fabrication/controller-F_Cu.gbr"
    copied_artifact = export_receipt.parent / artifact_path
    copied_artifact.write_bytes(_curved_region_bridge(tmp_path).read_bytes())
    refresh_release_artifact_hash(export_receipt, artifact_path)
    review_exit, review_cli, review_mcp = _surface_reports(
        tmp_path,
        root,
        export_receipt,
        electrical_receipt,
    )

    assert review_cli == review_mcp
    assert review_exit == 1
    assert review_cli.status == "REVIEW"
    assert any(finding.rule_id == "pcb.export_copper_short" for finding in review_cli.findings)


@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
def test_empty_d356_blocks_contact_inventory_review_on_cli_and_mcp(tmp_path: Path) -> None:
    root = tmp_path / "repository"
    export_receipt, electrical_receipt = _receipts(tmp_path, include_no_d356_rule=True)
    control_exit, control_cli, control_mcp = _surface_reports(
        tmp_path,
        root,
        export_receipt,
        electrical_receipt,
    )
    assert control_cli == control_mcp
    assert control_exit == 0
    assert control_cli.status == "PASS", control_cli.issues

    artifact_path = "fabrication/board.d356"
    d356 = export_receipt.parent / artifact_path
    d356.write_bytes(b"")
    refresh_release_artifact_hash(export_receipt, artifact_path)
    fault_exit, fault_cli, fault_mcp = _surface_reports(
        tmp_path,
        root,
        export_receipt,
        electrical_receipt,
    )

    assert fault_cli == fault_mcp
    assert fault_exit == 2
    assert fault_cli.status == "BLOCKED"
    assert fault_cli.topology is None
    assert not any(item.rule_id == NO_D356_RULE_ID for item in fault_cli.findings)
    assert any(
        "IPC-D-356 has no supported connected contacts" in issue for issue in fault_cli.issues
    )
