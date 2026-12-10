"""CLI/MCP parity for the opt-in source-bound PCB export review."""

from __future__ import annotations

import subprocess
import sys
from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling import pcb_export_lint
from kicad_tooling.hwrepo.contracts import parse_model_text, read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleMode
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.pcb_gerber_x2_review_models import PcbGerberX2ReviewReport
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
)
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_id,
)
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


def _run_cli(base: Path, root: Path) -> PcbGerberX2ReviewReport:
    exit_code, report = run_pcb_export_lint_cli(base, root)
    assert exit_code in {0, 2}
    return report


@pytest.mark.parametrize(
    ("policy", "expected_status", "expected_mode"),
    (
        (DesignLintPolicy(), "OFF", "off"),
        (
            DesignLintPolicy(
                rules=(
                    DesignLintRuleOverride(
                        rule_id="pcb.export_return_domain",
                        mode="review",
                        reason="Synthetic project explicitly enables return-domain review",
                    ),
                ),
            ),
            "BLOCKED",
            "review",
        ),
    ),
)
def test_pcb_export_lint_configuration_and_blocking_match_cli_and_mcp(
    tmp_path: Path,
    policy: DesignLintPolicy,
    expected_status: str,
    expected_mode: str,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, policy)
    commit_synthetic_checkout(root)

    cli_report = _run_cli(tmp_path, root)
    mcp_report = run_pcb_export_lint_mcp(root)

    assert cli_report == mcp_report
    assert cli_report.status == expected_status, cli_report.issues
    assert cli_report.rule_modes["pcb.export_return_domain"] == expected_mode
    assert len(cli_report.rule_modes) == 8
    assert cli_report.rule_modes["pcb.export_copper_no_d356_contact"] == "off"
    if expected_status == "BLOCKED":
        assert cli_report.issues
        assert "receipt" in cli_report.issues[0].casefold()
    else:
        assert cli_report.issues == ()


@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_no_d356_contact")
@pytest.mark.parametrize(
    ("mode", "fault", "expected_status"),
    (
        ("review", False, "PASS"),
        ("review", True, "REVIEW"),
        ("block", True, "FAIL"),
    ),
)
def test_enabled_return_domain_fault_control_and_modes_match_cli_mcp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mode: DesignLintRuleMode,
    fault: bool,
    expected_status: str,
) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.export_return_domain",
                mode=mode,
                reason="Synthetic project explicitly selects exported return review",
            ),
        )
    )
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        pcb_source=(FIXTURE_ROOT / "synthetic.kicad_pcb").read_bytes(),
    )
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    domains = (
        PcbReturnDomainRequirement(
            id="controller-return",
            basis="Synthetic direct return-domain requirement",
            topology="direct",
            endpoints=tuple(
                PcbReturnEndpointRequirement(
                    pad=pad,
                    net="RETURN_A",
                    footprint="Synthetic:ReturnContact",
                )
                for pad in ("J1.1", "J2.1")
            ),
        ),
    )
    settings = declare_synthetic_release_settings(root)
    electrical_contract = declare_synthetic_return_requirements(root, domains)
    commit_synthetic_checkout(root)
    configuration = capture_project_configuration_by_id(root, "controller")
    commit = subprocess.run(
        ("git", "-C", str(root), "rev-parse", "HEAD"),
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout.strip()
    export_receipt = install_synthetic_release_receipt(root, settings, fault=fault)
    electrical_receipt = install_synthetic_electrical_receipt(root, electrical_contract)

    export_relative = export_receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "kicad-team pcb-export-lint",
            "--root",
            str(root),
            "--project",
            "controller",
            "--export-receipt",
            export_relative,
            "--electrical-receipt",
            electrical_relative,
            "--format",
            "json",
        ],
    )
    cli_exit = pcb_export_lint.main()
    cli_report = parse_model_text(capsys.readouterr().out, PcbGerberX2ReviewReport)
    mcp_report = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)

    assert cli_report == mcp_report
    assert cli_report.status == expected_status, cli_report.issues
    assert cli_exit == (1 if expected_status in {"REVIEW", "FAIL"} else 0)
    assert cli_report.source is not None
    assert cli_report.source.commit == commit
    assert cli_report.source.clean
    assert cli_report.project_configuration_identity == configuration.identity
    assert cli_report.topology is not None
    assert cli_report.topology.source_commit == commit
    assert cli_report.topology.project_configuration_identity == configuration.identity
    roles = {binding.role for binding in cli_report.source_bindings}
    assert {
        "project_manifest",
        "checks_contract",
        "toolchains_catalog",
        "release_export_receipt",
        "electrical_receipt",
        "board",
        "native_snapshot",
        "native_command",
        "native_probe",
        "copper_gerber",
        "plated_drill",
        "nonplated_drill",
        "ipc_d356",
    } <= roles
    receipt_bindings = {
        binding.role: binding for binding in cli_report.source_bindings if binding.path is not None
    }
    assert (
        receipt_bindings["release_export_receipt"].sha256
        == sha256(export_receipt.read_bytes()).hexdigest()
    )
    assert (
        receipt_bindings["electrical_receipt"].sha256
        == sha256(electrical_receipt.read_bytes()).hexdigest()
    )

    if fault:
        findings = tuple(
            item for item in cli_report.findings if item.rule_id == "pcb.export_return_domain"
        )
        assert findings
        assert all(item.mode == mode and item.disposition == "OPEN" for item in findings)
    else:
        assert cli_report.findings == ()

        requirements_path = electrical_receipt.parent / "requirements.json"
        original_requirements = requirements_path.read_bytes()
        original_electrical_receipt = electrical_receipt.read_bytes()
        authored_contract = read_model(requirements_path, ElectricalAnalysisContract)
        tampered_contract = authored_contract.model_copy(
            update={
                "pcb_return_paths": authored_contract.pcb_return_paths.model_copy(
                    update={"basis": "Synthetic altered requirement, not project-authored"}
                )
            }
        )
        write_model(requirements_path, tampered_contract)
        report = read_model(electrical_receipt, ElectricalAnalysisReport)
        artifact_hashes = dict(report.artifacts_sha256)
        artifact_hashes["requirements.json"] = sha256(requirements_path.read_bytes()).hexdigest()
        write_model(
            electrical_receipt,
            report.model_copy(update={"artifacts_sha256": artifact_hashes}),
        )

        tampered_exit = pcb_export_lint.main()
        tampered_cli = parse_model_text(capsys.readouterr().out, PcbGerberX2ReviewReport)
        tampered_mcp = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)
        assert tampered_cli == tampered_mcp
        assert tampered_exit == 2
        assert tampered_cli.status == "BLOCKED"
        assert any(
            "project-authored electrical requirements" in issue for issue in tampered_cli.issues
        )

        requirements_path.write_bytes(original_requirements)
        electrical_receipt.write_bytes(original_electrical_receipt)

    gerber = root / "build/release/fabrication/controller-F_Cu.gbr"
    gerber.write_bytes(gerber.read_bytes() + b"\nsynthetic mutation\n")
    blocked_exit = pcb_export_lint.main()
    blocked_cli = parse_model_text(capsys.readouterr().out, PcbGerberX2ReviewReport)
    blocked_mcp = run_pcb_export_lint_mcp(root, export_relative, electrical_relative)
    assert blocked_cli == blocked_mcp
    assert blocked_exit == 2
    assert blocked_cli.status == "BLOCKED"
    assert any("changed release export" in item.casefold() for item in blocked_cli.issues)
