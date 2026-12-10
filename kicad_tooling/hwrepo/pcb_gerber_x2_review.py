"""Source-bound PCB export review using shared design-lint policy semantics."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, TypedDict

from .artifact_access import capture_artifact_digest
from .contracts import repo_path
from .design_lint_catalog import rule_catalog
from .design_lint_policy_indexes import DesignLintPolicyIndexes
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_project_sources import (
    DesignLintProjectSources,
    capture_design_lint_project_sources,
)
from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .design_lint_rule_models import DesignLintRuleCatalog
from .design_lint_rule_types import DesignLintRuleId, DesignLintRuleMode
from .evidence import capture_source_state, require_source_state_capture
from .model_primitives import Digest, RepositoryPath
from .pcb_gerber_x2_release_inputs import (
    PcbGerberX2ReleaseInputs,
    capture_current_pcb_gerber_x2_release_inputs,
)
from .pcb_gerber_x2_review_findings import apply_export_topology_policy
from .pcb_gerber_x2_review_models import (
    EXPORT_CONNECTIVITY_RULE_IDS,
    PcbGerberX2ReviewReport,
    PcbGerberX2ReviewRequest,
    PcbGerberX2SourceBinding,
)
from .pcb_gerber_x2_topology import evaluate_pcb_gerber_x2_topology
from .pcb_gerber_x2_topology_models import PcbGerberX2TopologyResult
from .project_configuration_identity_models import ProjectConfigurationIdentity
from .project_configuration_sources import ProjectConfigurationSources
from .source_state_models import SourceState


class _PcbExportReportContext(TypedDict):
    """Typed common fields passed into every PCB export review outcome."""

    project_id: str
    rule_catalog: DesignLintRuleCatalog
    rule_modes: dict[DesignLintRuleId, DesignLintRuleMode]
    source: SourceState | None
    project_configuration_identity: ProjectConfigurationIdentity | None
    project_manifest_sha256: Digest | None
    policy_path: RepositoryPath | None
    policy_sha256: Digest | None


def _relative_path(root: Path, path: Path) -> RepositoryPath:
    try:
        return path.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError(
            "PCB export review evidence must remain inside the project checkout"
        ) from exc


def _source_bindings(
    root: Path,
    configuration: ProjectConfigurationSources,
    export_receipt: Path,
    export_sha256: str,
    electrical_receipt: Path,
    electrical_sha256: str,
    inputs: PcbGerberX2ReleaseInputs,
) -> tuple[PcbGerberX2SourceBinding, ...]:
    identity = configuration.identity
    board_path = repo_path(root, configuration.config.project).with_suffix(".kicad_pcb")
    bindings = [
        PcbGerberX2SourceBinding(
            role="project_manifest",
            path=identity.project_manifest.path,
            sha256=identity.project_manifest.sha256,
        ),
        PcbGerberX2SourceBinding(
            role="checks_contract",
            path=identity.checks_contract.path,
            sha256=identity.checks_contract.sha256,
        ),
        PcbGerberX2SourceBinding(
            role="toolchains_catalog",
            path=identity.toolchains_catalog.path,
            sha256=identity.toolchains_catalog.sha256,
        ),
        PcbGerberX2SourceBinding(
            role="release_export_receipt",
            path=_relative_path(root, export_receipt),
            sha256=export_sha256,
        ),
        PcbGerberX2SourceBinding(
            role="electrical_receipt",
            path=_relative_path(root, electrical_receipt),
            sha256=electrical_sha256,
        ),
        PcbGerberX2SourceBinding(
            role="board",
            path=_relative_path(root, board_path),
            sha256=inputs.board_sha256,
        ),
        PcbGerberX2SourceBinding(
            role="native_snapshot", sha256=inputs.authorization.native_snapshot_sha256
        ),
        PcbGerberX2SourceBinding(
            role="native_command", sha256=inputs.authorization.native_command_sha256
        ),
        PcbGerberX2SourceBinding(role="native_probe", sha256=inputs.authorization.probe_sha256),
    ]
    bindings.extend(
        PcbGerberX2SourceBinding(
            role="copper_gerber",
            path=_relative_path(root, item.artifact.path),
            layer=item.layer,
            sha256=item.artifact.sha256,
        )
        for item in inputs.copper_layers
    )
    bindings.extend(
        (
            PcbGerberX2SourceBinding(
                role="plated_drill",
                path=_relative_path(root, inputs.plated_drill.path),
                sha256=inputs.plated_drill.sha256,
            ),
            PcbGerberX2SourceBinding(
                role="nonplated_drill",
                path=_relative_path(root, inputs.nonplated_drill.path),
                sha256=inputs.nonplated_drill.sha256,
            ),
            PcbGerberX2SourceBinding(
                role="ipc_d356",
                path=_relative_path(root, inputs.ipc_d356.path),
                sha256=inputs.ipc_d356.sha256,
            ),
        )
    )
    bindings.extend(
        PcbGerberX2SourceBinding(
            role="plated_drill",
            path=_relative_path(root, item.path),
            sha256=item.sha256,
        )
        for item in inputs.partial_plated_drills
    )
    return tuple(bindings)


def _report_context(
    project_id: str,
    catalog: DesignLintRuleCatalog,
    *,
    rule_modes: dict[DesignLintRuleId, DesignLintRuleMode] | None = None,
    sources: DesignLintProjectSources | None = None,
    source: SourceState | None = None,
) -> _PcbExportReportContext:
    """Build fields common to review outcomes without hiding missing identity."""
    policy_identity = None if sources is None else sources.policy_identity
    configuration = None if sources is None else sources.configuration
    return {
        "project_id": project_id,
        "rule_catalog": catalog,
        "rule_modes": {} if rule_modes is None else rule_modes,
        "source": source,
        "project_configuration_identity": (
            None if configuration is None else configuration.identity
        ),
        "project_manifest_sha256": (
            None if policy_identity is None else policy_identity.project_manifest_sha256
        ),
        "policy_path": None if policy_identity is None else policy_identity.policy_path,
        "policy_sha256": None if policy_identity is None else policy_identity.policy_sha256,
    }


def inspect_pcb_export_connectivity(
    root: Path,
    request: PcbGerberX2ReviewRequest,
) -> PcbGerberX2ReviewReport:
    """Evaluate opt-in export-connectivity rules with source and policy binding."""
    root = root.resolve()
    catalog = rule_catalog()
    rule_modes: dict[DesignLintRuleId, DesignLintRuleMode] | None = None
    sources: DesignLintProjectSources | None = None
    source_state: SourceState | None = None
    context = _report_context(request.project_id, catalog)
    try:
        sources = capture_design_lint_project_sources(root, request.project_id)
        sources.require_current(root)
        policy = sources.config.design_lint or DesignLintPolicy()
        policy_indexes = DesignLintPolicyIndexes(policy)
        mode_index = DesignLintRuleModeIndex(catalog, policy_indexes)
        rule_modes = {
            rule_id: mode_index.mode_for(rule_id) for rule_id in EXPORT_CONNECTIVITY_RULE_IDS
        }
        source_state = require_source_state_capture(
            capture_source_state(root),
            purpose="Current project source could not be captured for PCB export review",
        )
        context = _report_context(
            request.project_id,
            catalog,
            rule_modes=rule_modes,
            sources=sources,
            source=source_state,
        )
        if not any(mode != "off" for mode in rule_modes.values()):
            sources.require_current(root)
            return PcbGerberX2ReviewReport(status="OFF", **context)
        if not source_state.clean or source_state.commit is None:
            raise ValueError("PCB export review requires clean committed project source")
        if request.export_receipt is None or request.electrical_receipt is None:
            raise ValueError(
                "Enabled PCB export review requires both release export and electrical receipts"
            )
        export_path = repo_path(root, request.export_receipt)
        electrical_path = repo_path(root, request.electrical_receipt)
        export_digest = capture_artifact_digest(root, export_path).sha256
        electrical_digest = capture_artifact_digest(root, electrical_path).sha256
        inputs = capture_current_pcb_gerber_x2_release_inputs(
            root,
            export_path,
            electrical_path,
        )
        if (
            rule_modes["pcb.export_pin_relationship"] != "off"
            and not inputs.authorization.pin_relationships
        ):
            raise ValueError(
                "Enabled PCB pin-relationship review requires at least one authored "
                "common-net or separate-net pin relationship"
            )
        topology: PcbGerberX2TopologyResult = evaluate_pcb_gerber_x2_topology(
            inputs,
            return_domains_active=rule_modes["pcb.export_return_domain"] != "off",
        )
        if (
            capture_artifact_digest(root, export_path).sha256 != export_digest
            or capture_artifact_digest(root, electrical_path).sha256 != electrical_digest
        ):
            raise ValueError("PCB export review receipt changed during topology evaluation")
        sources.require_current(root)
        end_source = require_source_state_capture(
            capture_source_state(root),
            purpose="Project source could not be reverified after PCB export review",
        )
        if end_source != source_state:
            raise ValueError("Project source changed during PCB export review")
        findings = apply_export_topology_policy(topology.findings, rule_modes, policy_indexes)
        open_findings = tuple(item for item in findings if item.disposition == "OPEN")
        status: Literal["PASS", "REVIEW", "FAIL"]
        if not open_findings:
            status = "PASS"
        elif any(item.mode == "block" for item in open_findings):
            status = "FAIL"
        else:
            status = "REVIEW"
        bindings = _source_bindings(
            root,
            sources.configuration,
            export_path,
            export_digest,
            electrical_path,
            electrical_digest,
            inputs,
        )
        return PcbGerberX2ReviewReport(
            status=status,
            export_receipt=request.export_receipt,
            electrical_receipt=request.electrical_receipt,
            source_bindings=bindings,
            topology=topology,
            findings=findings,
            **context,
        )
    except (ImportError, OSError, RuntimeError, TypeError, ValueError) as exc:
        context = _report_context(
            request.project_id,
            catalog,
            rule_modes=rule_modes,
            sources=sources,
            source=source_state,
        )
        return PcbGerberX2ReviewReport(
            status="BLOCKED",
            export_receipt=request.export_receipt,
            electrical_receipt=request.electrical_receipt,
            issues=(str(exc) or type(exc).__name__,),
            **context,
        )
