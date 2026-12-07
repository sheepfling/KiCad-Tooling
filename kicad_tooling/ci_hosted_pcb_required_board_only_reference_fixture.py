"""Digest-pinned native fault/control for required board-only references."""

from __future__ import annotations

import shutil

from .ci_hosted_pcb_fixture_support import (
    HostedPcbFixtureContext,
    capture_verified_pcb_snapshot,
)
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import ContainerNetlistRunner
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.contracts import write_model
from .hwrepo.design_lint import evaluate
from .hwrepo.design_lint_finding_models import DesignLintRuleOverride
from .hwrepo.design_lint_report_models import DesignLintReport
from .hwrepo.evidence import digest
from .hwrepo.models import DesignLintPolicy
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.pcb_component_inventory import evaluate_native_component_inventory_coverage
from .hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from .hwrepo.project_models import ProjectKind


def pcb_required_board_only_reference_fixture_lane(
    context: HostedPcbFixtureContext,
    *,
    log: HostedLog,
) -> None:
    """Require exact native evidence to distinguish a missing reference and its control."""
    fixture_root = tooling_checkout_root() / (
        "tests/fixtures/design_lint/component-inventory-footprint-identity"
    )
    schematic_source = fixture_root / "control.kicad_sch"
    board_sources = {
        "fault": (
            fixture_root / "control.kicad_pcb",
            "23a19d40848ad3b6136f163ccf3ab64c53fef9185d696cde96323b66415d8913",
        ),
        "control": (
            fixture_root / "board-only-reference.kicad_pcb",
            "756ea1d3c6ef11343d91323e7f97e4baf90ec62bcd2adee022ad58c901cada30",
        ),
    }
    schematic_sha256 = "3acf612f93c0f2f48c6b469928ab9366fc2374644966b9bf07087c8a4cd808f8"
    if digest(schematic_source) != schematic_sha256:
        raise ValueError("Required board-only schematic fixture digest changed")
    for case, (source, expected_sha256) in board_sources.items():
        if digest(source) != expected_sha256:
            raise ValueError(f"Required board-only {case} PCB fixture digest changed")

    relative_project = context.scratch.relative_to(context.root) / "required-board-only.kicad_pro"
    project = context.root / relative_project
    schematic = project.with_suffix(".kicad_sch")
    board = project.with_suffix(".kicad_pcb")
    shutil.copyfile(schematic_source, schematic)
    config = context.config.model_copy(update={"project": relative_project.as_posix()})
    runner = ContainerNetlistRunner()
    netlist_path = context.scratch / "required-board-only.netlist.xml"
    netlist_command = runner.export(context.root, config, netlist_path)
    write_model(context.scratch / "required-board-only.netlist.command.json", netlist_command)
    if netlist_command.returncode != 0 or netlist_command.error is not None:
        raise ValueError(
            f"Required board-only native netlist export failed: {netlist_command.stderr}"
        )
    observed_netlist = read_netlist(netlist_path)
    netlist_sha256 = digest(netlist_path)
    if "J2" in {reference.casefold() for reference in observed_netlist.components}:
        raise ValueError("Required board-only fixture schematic unexpectedly contains J2")

    requirements = PcbRequiredBoardOnlyReferenceMap(
        basis="synthetic project-approved board-only reference requirement",
        requirements=(
            PcbRequiredBoardOnlyReference(
                reference="J2",
                footprint="Synthetic:Probe_Module",
                basis="must be present on the base PCB and omitted from the schematic",
            ),
        ),
    )
    results: dict[str, DesignLintReport] = {}
    board_hashes: dict[str, str] = {}
    snapshot_hashes: dict[str, str] = {}
    for case, (source, _) in board_sources.items():
        shutil.copyfile(source, board)
        board_sha256 = digest(board)
        board_hashes[case] = board_sha256
        snapshots: list[PcbConnectivitySnapshot] = []
        for repeat in ("first", "repeat"):
            receipt = context.scratch / f"required-board-only-{case}-{repeat}-receipt"
            snapshots.append(
                capture_verified_pcb_snapshot(
                    context,
                    config,
                    receipt,
                    expected_board_sha256=board_sha256,
                    purpose=f"required board-only {case} PCB",
                )
            )
        if snapshots[0] != snapshots[1]:
            raise ValueError(f"Required board-only {case} native evidence was not repeatable")
        receipt_path = (
            context.scratch / f"required-board-only-{case}-repeat-receipt" / "snapshot.json"
        )
        snapshot = snapshots[0]
        snapshot_hashes[case] = digest(receipt_path)
        coverage = evaluate_native_component_inventory_coverage(
            observed_netlist,
            snapshot,
            mode="off",
            netlist_sha256=netlist_sha256,
            board_path=board.relative_to(context.root).as_posix(),
            board_sha256=board_sha256,
            snapshot_path=receipt_path.relative_to(context.root).as_posix(),
            snapshot_sha256=snapshot_hashes[case],
            probe_sha256=snapshot.probe_sha256,
            required_board_only_reference_map=requirements,
            required_board_only_reference_mode="review",
        )
        if coverage.status != "COMPLETE":
            raise ValueError(coverage.issue or "Required board-only coverage did not complete")
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=f"native-required-board-only-{case}",
            project_kind=ProjectKind.PCB,
            selected_runner="container",
            source_hashes={
                schematic.relative_to(context.root).as_posix(): schematic_sha256,
                board.relative_to(context.root).as_posix(): board_sha256,
            },
            netlist_sha256=netlist_sha256,
            observed=observed_netlist,
        )
        results[case] = evaluate(
            coach.project_id,
            coach,
            DesignLintPolicy(
                pcb_required_board_only_reference_map=requirements,
                rules=(
                    DesignLintRuleOverride(
                        rule_id="pcb.required_board_only_reference",
                        mode="review",
                        reason="synthetic native fault/control fixture",
                    ),
                ),
            ),
            pcb_component_inventory_coverage=coverage,
        )

    fault = results["fault"]
    control = results["control"]
    fault_findings = tuple(
        item for item in fault.findings if item.rule_id == "pcb.required_board_only_reference"
    )
    control_findings = tuple(
        item for item in control.findings if item.rule_id == "pcb.required_board_only_reference"
    )
    if (
        fault.status != "REVIEW"
        or len(fault_findings) != 1
        or fault_findings[0].evidence.get("violations") != ("board_reference_missing",)
        or control.status != "PASS"
        or control_findings
    ):
        raise ValueError("Native required board-only reference fault/control changed")
    log.event(
        "pcb-required-board-only-reference-fixture/screen",
        "PASS",
        kicad_version=context.config.kicad_version,
        fault_reference="J2",
        fault_violations="board_reference_missing",
        control_reference="J2",
        control_mismatches="",
        native_netlist_and_board_evidence="true",
        repeated_evidence="stable",
        fault_board_sha256=board_hashes["fault"],
        control_board_sha256=board_hashes["control"],
        fault_snapshot_sha256=snapshot_hashes["fault"],
        control_snapshot_sha256=snapshot_hashes["control"],
    )
