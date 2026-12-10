"""Source-bound CLI/MCP regression for uncontacted exported copper review."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
)
from kicad_tooling.hwrepo.release_report_models import ReleaseExportReport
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

RULE_ID = "pcb.export_uncontacted_copper"
FINDING_CODE = "pcb.export_connectivity.uncontacted_copper"
NO_D356_RULE_ID = "pcb.export_copper_no_d356_contact"
NO_D356_FINDING_CODE = "pcb.export_connectivity.no_d356_contact"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
@pytest.mark.parametrize("no_contact_mode", ("off", "review"))
def test_export_island_and_missing_d356_contact_modes_match_cli_and_mcp(
    tmp_path: Path,
    no_contact_mode: Literal["off", "review"],
) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project opts into uncontacted exported-copper review",
            ),
            DesignLintRuleOverride(
                rule_id=NO_D356_RULE_ID,
                mode=no_contact_mode,
                reason=f"Synthetic project sets copper contact-inventory mode to {no_contact_mode}",
            ),
        )
    )
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        pcb_source=(FIXTURE_ROOT / "synthetic.kicad_pcb").read_bytes(),
    )
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    settings = declare_synthetic_release_settings(root)
    return_contract = declare_synthetic_return_requirements(
        root,
        (
            PcbReturnDomainRequirement(
                id="controller-return",
                basis="Synthetic return contract needed by the shared export-review service",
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
        ),
    )
    commit_synthetic_checkout(root)
    receipt = install_synthetic_release_receipt(root, settings, fault=False)
    electrical_receipt = install_synthetic_electrical_receipt(root, return_contract)
    receipt_relative = receipt.relative_to(root).as_posix()
    electrical_relative = electrical_receipt.relative_to(root).as_posix()

    control_exit, cli_control = run_pcb_export_lint_cli(
        tmp_path, root, receipt_relative, electrical_relative
    )
    mcp_control = run_pcb_export_lint_mcp(root, receipt_relative, electrical_relative)
    assert control_exit == 0, cli_control.issues
    assert cli_control == mcp_control
    assert cli_control.status == "PASS"
    assert not any(item.rule_id == RULE_ID for item in cli_control.findings)

    artifact_relative = "fabrication/controller-F_Cu.gbr"
    gerber = receipt.parent / artifact_relative
    contents = gerber.read_text(encoding="ascii")
    end = "M02*"
    island = "%TO.N,RETURN_A*%\nD13*\nX40000000Y-30000000D02*\nX41000000Y-30000000D01*\n%TD*%\nM02*"
    assert contents.count(end) == 1
    no_contact_island = (
        "%TO.N,UNREFERENCED*%\nD13*\nX50000000Y-30000000D02*\nX51000000Y-30000000D01*\n%TD*%\nM02*"
    )
    mutated = contents.replace(end, island, 1)
    assert mutated.count(end) == 1
    gerber.write_text(mutated.replace(end, no_contact_island, 1), encoding="ascii")
    export_report = read_model(receipt, ReleaseExportReport)
    artifact_hashes = dict(export_report.artifacts_sha256)
    artifact_hashes[artifact_relative] = digest(gerber)
    write_model(receipt, export_report.model_copy(update={"artifacts_sha256": artifact_hashes}))

    fault_exit, cli_fault = run_pcb_export_lint_cli(
        tmp_path, root, receipt_relative, electrical_relative
    )
    mcp_fault = run_pcb_export_lint_mcp(root, receipt_relative, electrical_relative)
    assert fault_exit == 1
    assert cli_fault == mcp_fault
    assert cli_fault.status == "REVIEW"
    assert cli_fault.source is not None and cli_fault.source.clean
    assert cli_fault.topology is not None
    topology_findings = tuple(
        item for item in cli_fault.topology.findings if item.code == FINDING_CODE
    )
    assert len(topology_findings) == 1
    assert "F.Cu:object-" in topology_findings[0].summary
    no_contact_findings = tuple(
        item for item in cli_fault.topology.findings if item.code == NO_D356_FINDING_CODE
    )
    assert len(no_contact_findings) == 1
    assert no_contact_findings[0].nets == ("UNREFERENCED",)
    assert sha256(gerber.read_bytes()).hexdigest() in no_contact_findings[0].evidence_sha256
    no_contact_policy = next(item for item in cli_fault.findings if item.rule_id == NO_D356_RULE_ID)
    assert no_contact_policy.mode == no_contact_mode
    assert no_contact_policy.disposition == ("RULE_OFF" if no_contact_mode == "off" else "OPEN")
    binding = next(
        item
        for item in cli_fault.source_bindings
        if item.role == "copper_gerber" and item.layer == "F.Cu"
    )
    assert binding.sha256 == sha256(gerber.read_bytes()).hexdigest()
