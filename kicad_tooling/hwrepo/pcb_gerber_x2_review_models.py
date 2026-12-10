"""Typed policy and report boundary for exported PCB connectivity review."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .design_lint_finding_models import DesignLintFinding
from .design_lint_rule_models import DesignLintRuleCatalog
from .design_lint_rule_types import DesignLintRuleId, DesignLintRuleMode
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .pcb_gerber_x2_topology_models import PcbGerberX2TopologyResult
from .project_configuration_identity_models import ProjectConfigurationIdentity
from .source_state_models import SourceState

EXPORT_CONNECTIVITY_RULE_IDS: tuple[DesignLintRuleId, ...] = (
    "pcb.export_copper_open",
    "pcb.export_copper_short",
    "pcb.export_plated_span",
    "pcb.export_contact_identity",
    "pcb.export_return_domain",
    "pcb.export_pin_relationship",
    "pcb.export_uncontacted_copper",
    "pcb.export_copper_no_d356_contact",
)


def _empty_rule_modes() -> dict[DesignLintRuleId, DesignLintRuleMode]:
    """Return a typed empty project rule-mode mapping for blocked reports."""
    return {}


class PcbGerberX2ReviewRequest(StrictModel):
    """Select source-bound release and electrical receipts for one project's lint rule."""

    project_id: Identifier
    export_receipt: RepositoryPath | None = None
    electrical_receipt: RepositoryPath | None = None


class PcbGerberX2SourceBinding(StrictModel):
    """Identify one project, native, or exported source used by the review."""

    role: Literal[
        "project_manifest",
        "checks_contract",
        "toolchains_catalog",
        "release_export_receipt",
        "electrical_receipt",
        "native_snapshot",
        "native_command",
        "native_probe",
        "board",
        "copper_gerber",
        "plated_drill",
        "nonplated_drill",
        "ipc_d356",
    ]
    path: RepositoryPath | None = None
    layer: NonEmptyText | None = None
    sha256: Digest

    @model_validator(mode="after")
    def layer_only_names_copper_gerber(self) -> PcbGerberX2SourceBinding:
        if self.layer is not None and self.role != "copper_gerber":
            raise ValueError("Only copper Gerber source bindings can name a layer")
        if self.role == "copper_gerber" and self.layer is None:
            raise ValueError("Copper Gerber source bindings must name their exact layer")
        return self


class PcbGerberX2ReviewReport(StrictModel):
    """Policy-resolved, reproducible report for source-bound PCB export topology."""

    schema_version: Literal["1"] = "1"
    lane: Literal["PCB_EXPORT_CONNECTIVITY"] = "PCB_EXPORT_CONNECTIVITY"
    project_id: Identifier
    status: Literal["OFF", "PASS", "REVIEW", "FAIL", "BLOCKED"]
    rule_modes: dict[DesignLintRuleId, DesignLintRuleMode] = Field(
        default_factory=_empty_rule_modes
    )
    source: SourceState | None = None
    project_configuration_identity: ProjectConfigurationIdentity | None = None
    project_manifest_sha256: Digest | None = None
    policy_path: RepositoryPath | None = None
    policy_sha256: Digest | None = None
    rule_catalog: DesignLintRuleCatalog
    export_receipt: RepositoryPath | None = None
    electrical_receipt: RepositoryPath | None = None
    source_bindings: tuple[PcbGerberX2SourceBinding, ...] = ()
    topology: PcbGerberX2TopologyResult | None = None
    findings: tuple[DesignLintFinding, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def report_status_matches_policy(self) -> PcbGerberX2ReviewReport:
        open_findings = tuple(item for item in self.findings if item.disposition == "OPEN")
        blocking_findings = tuple(item for item in open_findings if item.mode == "block")
        review_findings = tuple(item for item in open_findings if item.mode == "review")
        enabled = any(mode != "off" for mode in self.rule_modes.values())
        rule_mode_ids = set(self.rule_modes)
        if not rule_mode_ids <= set(EXPORT_CONNECTIVITY_RULE_IDS):
            raise ValueError("PCB export report contains an unknown rule mode")
        if self.status != "BLOCKED" and rule_mode_ids != set(EXPORT_CONNECTIVITY_RULE_IDS):
            raise ValueError("PCB export report must resolve every rule mode")
        if self.status == "OFF":
            if enabled or self.topology is not None or self.findings or self.issues:
                raise ValueError("OFF PCB export review cannot contain evaluated topology")
        elif self.status == "BLOCKED":
            if not self.issues:
                raise ValueError("BLOCKED PCB export review needs a captured issue")
        elif not enabled or self.topology is None or self.issues:
            raise ValueError("Evaluated PCB export report needs enabled policy and topology")
        elif self.status == "PASS" and open_findings:
            raise ValueError("PASS PCB export report cannot contain open findings")
        elif self.status == "REVIEW" and (blocking_findings or not review_findings):
            raise ValueError("REVIEW PCB export report needs only open review-mode findings")
        elif self.status == "FAIL" and not blocking_findings:
            raise ValueError("FAIL PCB export report needs open blocking-mode findings")
        if any(self.rule_modes.get(item.rule_id) != item.mode for item in self.findings):
            raise ValueError("PCB export finding mode differs from its project rule mode")
        if any(item.rule_id not in self.rule_modes for item in self.findings):
            raise ValueError("PCB export report contains an unconfigured rule finding")
        if (
            self.topology is not None
            and self.project_id != self.topology.project_configuration_identity.project_id
        ):
            raise ValueError("PCB export topology belongs to another project")
        return self
