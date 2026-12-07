"""Digest-pinned native fault/control for authored board-only NPTH geometry."""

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
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from .hwrepo.project_models import ProjectKind


def pcb_required_board_only_hole_geometry_fixture_lane(
    context: HostedPcbFixtureContext,
    *,
    log: HostedLog,
) -> None:
    """Require repeatable native evidence for circular and obround NPTH faults."""
    fixture_root = tooling_checkout_root() / (
        "tests/fixtures/design_lint/pcb-required-board-only-hole-geometry"
    )
    schematic_source = tooling_checkout_root() / (
        "tests/fixtures/design_lint/component-inventory-footprint-identity/control.kicad_sch"
    )
    if (
        digest(schematic_source)
        != "3acf612f93c0f2f48c6b469928ab9366fc2374644966b9bf07087c8a4cd808f8"
    ):
        raise ValueError("Board-only hole schematic fixture digest changed")
    board_sources = {
        "fault": (
            fixture_root / "fault.kicad_pcb",
            "577a4ea855585ac8bacd9e6533b6bf73eaa96191a250d5d84bd6338cb91f381c",
        ),
        "control": (
            fixture_root / "control.kicad_pcb",
            "a20d12920d97583a4eb62136746909f6ad87f1d0f71246810c327f12ff4460e3",
        ),
        "obround_fault": (
            fixture_root / "obround-fault.kicad_pcb",
            "f103f80fb156cdd709984e51341e1a692d2584568f61ac807a9e50f85d5d2d5a",
        ),
        "obround_control": (
            fixture_root / "obround-control.kicad_pcb",
            "e66f9c5632994b9d1ee959e9e2437bb75640a628239335987b73563abcea22ac",
        ),
    }
    for case, (source, expected_digest) in board_sources.items():
        if digest(source) != expected_digest:
            raise ValueError(f"Required board-only hole {case} PCB fixture digest changed")
    board_digests = {case: expected for case, (_, expected) in board_sources.items()}
    relative_project = context.scratch.relative_to(context.root) / "required-hole.kicad_pro"
    project = context.root / relative_project
    schematic = project.with_suffix(".kicad_sch")
    board = project.with_suffix(".kicad_pcb")
    shutil.copyfile(schematic_source, schematic)
    config = context.config.model_copy(update={"project": relative_project.as_posix()})
    netlist_path = context.scratch / "required-hole.netlist.xml"
    netlist_command = ContainerNetlistRunner().export(context.root, config, netlist_path)
    write_model(context.scratch / "required-hole.netlist.command.json", netlist_command)
    if netlist_command.returncode != 0 or netlist_command.error is not None:
        raise ValueError(f"Required hole native netlist export failed: {netlist_command.stderr}")
    observed_netlist = read_netlist(netlist_path)
    netlist_sha256 = digest(netlist_path)
    if "h1" in {item.casefold() for item in observed_netlist.components}:
        raise ValueError("Synthetic hole fixture schematic unexpectedly contains H1")

    circular_requirements = PcbRequiredBoardOnlyReferenceMap(
        schema_version="2",
        basis="synthetic reviewed mechanical drawing requirement",
        requirements=(
            PcbRequiredBoardOnlyReference(
                reference="H1",
                footprint="Synthetic:Mount_Hole",
                basis="must have a 3.2 mm NPTH centered at the drawing coordinate",
                holes=(
                    PcbRequiredBoardOnlyHoleGeometry(
                        id="mount-1",
                        center_nm=(40_000_000, 30_000_000),
                        position_tolerance_nm=50_000,
                        drill_diameter_nm=3_200_000,
                        drill_tolerance_nm=25_000,
                    ),
                ),
            ),
        ),
    )
    obround_requirements = PcbRequiredBoardOnlyReferenceMap(
        schema_version="3",
        basis="synthetic reviewed obround drawing requirement",
        requirements=(
            PcbRequiredBoardOnlyReference(
                reference="H1",
                footprint="Synthetic:Mount_Hole",
                basis="must have a horizontal 4 mm by 2 mm NPTH obround slot",
                holes=(
                    PcbRequiredBoardOnlyHoleGeometry(
                        id="mount-slot-1",
                        shape="obround",
                        centerline_endpoints_nm=(
                            (39_000_000, 30_000_000),
                            (41_000_000, 30_000_000),
                        ),
                        centerline_tolerance_nm=50_000,
                        drill_width_nm=2_000_000,
                        drill_width_tolerance_nm=25_000,
                    ),
                ),
            ),
        ),
    )
    requirement_maps = {
        "fault": circular_requirements,
        "control": circular_requirements,
        "obround_fault": obround_requirements,
        "obround_control": obround_requirements,
    }
    reports: dict[str, DesignLintReport] = {}
    native_hashes: dict[str, tuple[str, str]] = {}
    native_snapshots: dict[str, PcbConnectivitySnapshot] = {}
    for case, (source, _) in board_sources.items():
        shutil.copyfile(source, board)
        board_sha256 = digest(board)
        if board_sha256 != board_digests[case]:
            raise ValueError(f"Required hole {case} fixture digest changed during copy")
        snapshots = tuple(
            capture_verified_pcb_snapshot(
                context,
                config,
                context.scratch / f"required-hole-{case}-{repeat}-receipt",
                expected_board_sha256=board_sha256,
                purpose=f"required board-only hole {case} PCB",
                include_drill_hole_inventory=True,
            )
            for repeat in ("first", "repeat")
        )
        if snapshots[0] != snapshots[1] or snapshots[0].schema_version != "26":
            raise ValueError(
                f"Required board-only hole {case} evidence is not repeatable schema 26"
            )
        native_snapshots[case] = snapshots[0]
        receipt_path = context.scratch / f"required-hole-{case}-repeat-receipt" / "snapshot.json"
        snapshot_sha256 = digest(receipt_path)
        native_hashes[case] = (board_sha256, snapshot_sha256)
        coverage = evaluate_native_component_inventory_coverage(
            observed_netlist,
            snapshots[0],
            mode="off",
            netlist_sha256=netlist_sha256,
            board_path=board.relative_to(context.root).as_posix(),
            board_sha256=board_sha256,
            snapshot_path=receipt_path.relative_to(context.root).as_posix(),
            snapshot_sha256=snapshot_sha256,
            probe_sha256=snapshots[0].probe_sha256,
            required_board_only_reference_map=requirement_maps[case],
            required_board_only_reference_mode="review",
        )
        if coverage.required_board_only_reference_coverage.status != "COMPLETE":
            raise ValueError(
                "Native board-only hole requirement coverage did not complete: "
                f"status={coverage.required_board_only_reference_coverage.status}, "
                f"issue={coverage.required_board_only_reference_coverage.issue}"
            )
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=f"native-required-hole-{case}",
            project_kind=ProjectKind.PCB,
            selected_runner="container",
            source_hashes={
                schematic.relative_to(context.root).as_posix(): digest(schematic),
                board.relative_to(context.root).as_posix(): board_sha256,
            },
            netlist_sha256=netlist_sha256,
            observed=observed_netlist,
        )
        reports[case] = evaluate(
            coach.project_id,
            coach,
            DesignLintPolicy(
                pcb_required_board_only_reference_map=requirement_maps[case],
                rules=(
                    DesignLintRuleOverride(
                        rule_id="pcb.required_board_only_reference",
                        mode="review",
                        reason="synthetic native hole fault/control fixture",
                    ),
                ),
            ),
            pcb_component_inventory_coverage=coverage,
        )

    fault = reports["fault"]
    control = reports["control"]
    fault_findings = tuple(
        item for item in fault.findings if item.rule_id == "pcb.required_board_only_reference"
    )
    control_findings = tuple(
        item for item in control.findings if item.rule_id == "pcb.required_board_only_reference"
    )
    obround_fault = reports["obround_fault"]
    obround_control = reports["obround_control"]
    obround_fault_findings = tuple(
        item
        for item in obround_fault.findings
        if item.rule_id == "pcb.required_board_only_reference"
    )
    obround_control_findings = tuple(
        item
        for item in obround_control.findings
        if item.rule_id == "pcb.required_board_only_reference"
    )
    slot_control_hole = next(
        item
        for item in native_snapshots["obround_control"].drill_holes
        if item.footprint_reference == "H1"
    )
    slot_fault_hole = next(
        item
        for item in native_snapshots["obround_fault"].drill_holes
        if item.footprint_reference == "H1"
    )
    if (
        fault.status != "REVIEW"
        or len(fault_findings) != 1
        or fault_findings[0].evidence.get("violations") != ("required_hole_geometry_mismatch",)
        or control.status != "PASS"
        or control_findings
        or obround_fault.status != "REVIEW"
        or len(obround_fault_findings) != 1
        or obround_fault_findings[0].evidence.get("violations")
        != ("required_hole_geometry_mismatch",)
        or obround_control.status != "PASS"
        or obround_control_findings
        or slot_control_hole.shape != "oval"
        or slot_control_hole.centerline_endpoints_nm
        != ((39_000_000, 30_000_000), (41_000_000, 30_000_000))
        or slot_fault_hole.shape != "oval"
        or set(slot_fault_hole.centerline_endpoints_nm or ())
        != {(40_000_000, 31_000_000), (40_000_000, 29_000_000)}
    ):
        raise ValueError("Native required board-only geometry fault/control changed")
    log.event(
        "pcb-required-board-only-hole-geometry-fixture/screen",
        "PASS",
        kicad_version=context.config.kicad_version,
        fault_reference="H1",
        fault_violations="required_hole_geometry_mismatch",
        control_reference="H1",
        control_mismatches="",
        obround_fault_reference="H1",
        obround_fault_violations="required_hole_geometry_mismatch",
        obround_control_reference="H1",
        obround_control_mismatches="",
        native_inventory="circular-and-obround-npth-center-drill-and-axis",
        repeated_evidence="stable",
        fault_board_sha256=native_hashes["fault"][0],
        control_board_sha256=native_hashes["control"][0],
        fault_snapshot_sha256=native_hashes["fault"][1],
        control_snapshot_sha256=native_hashes["control"][1],
        obround_fault_board_sha256=native_hashes["obround_fault"][0],
        obround_control_board_sha256=native_hashes["obround_control"][0],
        obround_fault_snapshot_sha256=native_hashes["obround_fault"][1],
        obround_control_snapshot_sha256=native_hashes["obround_control"][1],
    )
