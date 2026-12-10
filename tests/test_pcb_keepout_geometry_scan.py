"""Fault/control coverage through the source-bound PCB geometry scan."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from kicad_tooling.hwrepo.design_lint_pcb_geometry_scan import scan_pcb_geometry
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.discovery import ProjectConfig
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_geometry_receipts import write_pcb_geometry_snapshot
from kicad_tooling.hwrepo.pcb_keepout_models import PcbKeepoutMap
from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbValidationContract,
    ProjectKind,
)
from tests.test_pcb_keepouts import area, mapping_for, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_PROJECT = "projects/synthetic/board.kicad_pro"
_BOARD = "projects/synthetic/board.kicad_pcb"
_NETLIST_RULES = (
    "pcb.schematic_component_inventory",
    "pcb.schematic_pcb_dnp_mismatch",
    "pcb.schematic_pcb_value_mismatch",
    "pcb.schematic_pcb_pad_net_mismatch",
    "pcb.board_only_footprint",
)


def _project_config() -> ProjectConfig:
    return ProjectConfig(
        schema_version="1",
        kind=ProjectKind.PCB,
        assurance_profile="training",
        not_for_manufacture=True,
        project_id="synthetic-keepout-scan",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id="kicad-10.0.5",
        kicad_version="10.0.5",
        image="registry.example/kicad:10.0.5@sha256:" + "b" * 64,
        project=_PROJECT,
        source_roots=("projects/synthetic",),
        required_inputs=(_BOARD,),
        validation=PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )


def _run_scan(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    observed_area,
    authored_map: PcbKeepoutMap,
):
    config = _project_config()
    board = root / _BOARD
    board.parent.mkdir(parents=True)
    board.write_text("(synthetic source-bound PCB fixture)\n", encoding="utf-8")
    board_sha256 = digest(board)
    netlist = NetlistContract(components={}, nets={})
    netlist_sha256 = hashlib.sha256(netlist.model_dump_json().encode("utf-8")).hexdigest()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id=config.project_id,
        project_kind=ProjectKind.PCB,
        source_hashes={_BOARD: board_sha256},
        netlist_sha256=netlist_sha256,
        observed=netlist,
    )
    policy = DesignLintPolicy(
        pcb_keepout_map=authored_map,
        rules=tuple(
            DesignLintRuleOverride(
                rule_id=rule_id,
                mode="off",
                reason="Synthetic scan fixture isolates project-mapped keepout coverage",
            )
            for rule_id in _NETLIST_RULES
        ),
    )

    def capture(_root, _config, _coach, output, **_kwargs):
        assert _root == root
        assert _config == config
        assert _coach == coach
        output.mkdir(parents=True, exist_ok=True)
        native_snapshot = snapshot((observed_area,)).model_copy(
            update={"board_sha256": board_sha256}
        )
        command = CommandEvidence(
            argv=("kicad-cli", "pcb", "export", "netlist"),
            started_utc="2026-01-01T00:00:00Z",
            returncode=0,
        )
        snapshot_path = output / "snapshot.json"
        write_pcb_geometry_snapshot(snapshot_path, native_snapshot)
        command_path = output / "native.command.json"
        command_path.write_text(command.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return PcbGeometrySourceEvidence(
            board_path=_BOARD,
            board_sha256=board_sha256,
            snapshot_relative_path=snapshot_path.relative_to(root).as_posix(),
            snapshot_path=snapshot_path,
            snapshot_sha256=digest(snapshot_path),
            probe_sha256=native_snapshot.probe_sha256,
            snapshot=native_snapshot,
            command=command,
            command_path=command_path,
            command_sha256=digest(command_path),
        )

    monkeypatch.setattr(
        "kicad_tooling.hwrepo.design_lint_pcb_geometry_scan.capture_pcb_geometry_source",
        capture,
    )
    coverage = scan_pcb_geometry(
        root,
        config,
        coach,
        policy,
        root / "build/native/summary.json",
    )
    report = evaluate(
        config.project_id,
        coach,
        policy,
        pcb_keepout_coverage=coverage.keepout,
    )
    return coverage.keepout, report


def test_source_bound_scan_reports_keepout_geometry_mismatch_as_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = area()
    observed = area(outline=((0, 0), (0, 2_001_000), (3_000_000, 2_001_000), (3_000_000, 0)))

    coverage, report = _run_scan(
        tmp_path,
        monkeypatch,
        observed_area=observed,
        authored_map=mapping_for(expected),
    )

    assert coverage.status == "INCOMPLETE"
    assert coverage.board_sha256 == digest(tmp_path / _BOARD)
    assert coverage.snapshot_sha256 is not None
    assert report.status == "REVIEW"
    (finding,) = tuple(
        item for item in report.findings if item.rule_id == "pcb.keepout_intent_coverage"
    )
    assert finding.disposition == "OPEN"
    assert any("geometry differs" in issue for issue in finding.evidence["issues"])


def test_source_bound_scan_accepts_exact_reviewed_keepout_control(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = area()

    coverage, report = _run_scan(
        tmp_path,
        monkeypatch,
        observed_area=expected,
        authored_map=mapping_for(expected),
    )

    assert coverage.status == "COMPLETE"
    assert coverage.entries[0].status == "COMPLETE"
    assert (
        coverage.entries[0].observed_geometry_sha256 == coverage.entries[0].expected_geometry_sha256
    )
    assert report.status == "PASS"
    assert report.findings == ()
