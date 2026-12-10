"""Source-bound courtyard-edge DRC reports for hash-seed tests."""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

from kicad_tooling.hwrepo.contracts import model_json_bytes, read_model, write_model
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_pcb_drc_candidate_binding import (
    PcbDrcCandidateSourceIdentity,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    CommandEvidence,
    ContractCoachReport,
    NetlistContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.pcb_drc_source_evidence import source_inventory_sha256
from kicad_tooling.hwrepo.pcb_mechanical_edge_clearance import (
    mechanical_edge_rule_coverage_candidates,
)
from kicad_tooling.hwrepo.pcb_mechanical_edge_models import (
    PcbMechanicalEdgeClearanceMap,
    PcbMechanicalEdgeClearanceRequirement,
)
from kicad_tooling.hwrepo.project_configuration_sources import capture_project_configuration_by_id
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.json_types import JsonObject
from tests.synthetic_design_lint_project import synthetic_design_lint_project

_PROJECT_ID = "synthetic-mechanical-edge-clearance"
_KICAD_VERSION = "10.0.5"
_EXACT_RULE = """(version 1)
(rule "front-mechanical-board-edge-clearance"
  (layer "F.Courtyard")
  (constraint physical_clearance (min 1.5mm))
  (condition "B.Layer == 'Edge.Cuts'"))
"""


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def mechanical_edge_report(*, fault: bool) -> JsonObject:
    """Build a source-hashed rule-coverage fault or exact-coverage control."""
    with tempfile.TemporaryDirectory(prefix="mechanical-edge-hashseed-") as temporary:
        base = Path(temporary)
        rule_source = _EXACT_RULE.replace("1.5mm", "1.0mm", 1) if fault else _EXACT_RULE
        requirement_map = PcbMechanicalEdgeClearanceMap(
            basis="Synthetic reviewed connector-body clearance requirement",
            requirements=(
                PcbMechanicalEdgeClearanceRequirement(
                    id="front-edge",
                    basis="Synthetic mechanical drawing",
                    courtyard_layer="F.Courtyard",
                    rule_name="front-mechanical-board-edge-clearance",
                    minimum_clearance_nm=1_500_000,
                ),
            ),
        )
        policy = DesignLintPolicy(pcb_mechanical_edge_clearance_map=requirement_map)
        root, summary_path = synthetic_design_lint_project(
            base,
            policy,
            project_id=_PROJECT_ID,
            kicad_version=_KICAD_VERSION,
            image="ghcr.io/kicad/kicad:10.0.5@sha256:" + "a" * 64,
            custom_rules_source=rule_source,
        )
        project_sources = capture_project_configuration_by_id(root, _PROJECT_ID)
        config = project_sources.config
        project_path = root / config.project
        board_path = project_path.with_suffix(".kicad_pcb")
        rules_path = project_path.with_suffix(".kicad_dru")
        native_directory = summary_path.parent
        source_hashes = hash_project_sources(root, config.source_roots)
        project_relative = project_path.relative_to(root).as_posix()
        board_relative = board_path.relative_to(root).as_posix()
        rules_relative = rules_path.relative_to(root).as_posix()
        drc_path = native_directory / "drc.json"
        drc_relative = drc_path.relative_to(root).as_posix()
        drc_bytes = json.dumps(
            {
                "fixture": "synthetic-only; KiCad was not invoked",
                "kicad_version": _KICAD_VERSION,
                "source": board_path.name,
                "ignored_checks": [],
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        drc_path.write_bytes(drc_bytes)

        command = CommandEvidence(
            argv=(
                "kicad-cli",
                "pcb",
                "drc",
                "--format",
                "json",
                "--severity-all",
                "--output",
                drc_relative,
                board_relative,
            ),
            started_utc="2026-10-23T00:00:00Z",
            returncode=0,
        )
        command_path = native_directory / "drc.command.json"
        write_model(command_path, command)
        summary = read_model(summary_path, ValidationSummary)
        checks = dict(summary.checks)
        checks["drc"] = CheckEvidence(status="PASS", returncode=0, findings=0)
        summary = summary.model_copy(
            update={
                "checks": checks,
                "status": "PASS",
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "drc.json": _sha256(drc_bytes),
                    "drc.command.json": _sha256(command_path.read_bytes()),
                },
            }
        )
        write_model(summary_path, summary)
        observed = NetlistContract(components={}, nets={})
        netlist_sha256 = _sha256(model_json_bytes(observed))
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=_PROJECT_ID,
            project_kind=config.kind,
            source_hashes=source_hashes,
            netlist_sha256=netlist_sha256,
            observed=observed,
        )
        current_source_identity = PcbDrcCandidateSourceIdentity(
            project_id=_PROJECT_ID,
            project_kind=config.kind,
            kicad_version=config.kicad_version,
            source_hashes=source_hashes,
        )
        candidates = mechanical_edge_rule_coverage_candidates(
            root,
            project_sources,
            policy,
            source_hashes,
            native_directory,
        )
        report = evaluate(
            _PROJECT_ID,
            coach,
            policy,
            pcb_dru_rule_candidates=candidates,
            current_pcb_drc_source_identity=current_source_identity,
        )

        return {
            "requirement_sha256": _sha256(requirement_map.model_dump_json().encode("utf-8")),
            "source_inventory_sha256": source_inventory_sha256(source_hashes),
            "project_sha256": source_hashes[project_relative],
            "board_sha256": source_hashes[board_relative],
            "rules_sha256": source_hashes[rules_relative],
            "native_summary_sha256": _sha256(summary_path.read_bytes()),
            "native_drc_sha256": _sha256(drc_path.read_bytes()),
            "netlist_sha256": netlist_sha256,
            "report": report.model_dump(mode="json"),
        }


def report_cases() -> JsonObject:
    """Return a weak-rule fault and exact-rule coverage control."""
    return {
        "pcb_mechanical_edge_coverage_fault": mechanical_edge_report(fault=True),
        "pcb_mechanical_edge_coverage_control": mechanical_edge_report(fault=False),
    }
