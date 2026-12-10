"""Source-bound release assurance and approval policy inputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .catalog_source_documents import (
    CatalogSourceDocument,
    read_catalog_document,
    require_catalog_document_current,
)
from .discovery import ProjectRegistrySnapshot, require_project_registry_snapshot_current
from .governance_records import (
    GovernanceTeamPolicyDocument,
    read_governance_team_policy,
    require_governance_document_current,
)
from .release_contract_models import (
    ReleaseAssurancePolicy,
    ReleasePoliciesCatalog,
)
from .release_model_types import ReleaseClass


@dataclass(frozen=True, slots=True)
class ReleasePolicyInputs:
    """Assurance and optional approval policy documents from one registry route."""

    registry_snapshot: ProjectRegistrySnapshot
    release_policies: CatalogSourceDocument[ReleasePoliciesCatalog] | None
    release_policies_issue: str | None
    team_policy_requested: bool
    team_policy: GovernanceTeamPolicyDocument | None
    team_policy_issue: str | None

    def __post_init__(self) -> None:
        if (self.release_policies is None) == (self.release_policies_issue is None):
            raise ValueError("Release assurance capture requires a document or one issue")
        if self.team_policy_requested:
            if (self.team_policy is None) == (self.team_policy_issue is None):
                raise ValueError("Requested team policy capture requires a document or one issue")
        elif self.team_policy is not None or self.team_policy_issue is not None:
            raise ValueError("Unrequested team policy cannot be retained")
        if self.release_policies is not None and (
            self.release_policies.source.path
            != self.registry_snapshot.registry.catalogs.release_policies
        ):
            raise ValueError("Release assurance source differs from the captured registry route")
        if self.team_policy is not None and (
            self.team_policy.source.path
            != self.registry_snapshot.discovery.repository_configuration.value.layout.team_policy
        ):
            raise ValueError("Team policy source differs from the captured repository layout")

    def assurance_policy(self, release_class: ReleaseClass) -> ReleaseAssurancePolicy:
        """Resolve exactly one assurance floor from the retained catalog document."""
        if self.release_policies is None:
            raise ValueError(self.release_policies_issue or "Release policies were not captured")
        matching = tuple(
            policy
            for policy in self.release_policies.value.policies
            if policy.release_class is release_class
        )
        if len(matching) != 1:
            raise ValueError(f"Need exactly one assurance policy for {release_class.value}")
        return matching[0]

    def require_team_policy(self) -> GovernanceTeamPolicyDocument:
        """Return the captured approval policy or its precise capture failure."""
        if not self.team_policy_requested:
            raise ValueError("Team policy was not captured because this manifest has no approval")
        if self.team_policy is None:
            raise ValueError(self.team_policy_issue or "Team policy was not captured")
        return self.team_policy

    def require_current(self, root: Path) -> None:
        """Reject policy use after the registry route or retained documents change."""
        require_project_registry_snapshot_current(root, self.registry_snapshot)
        if self.release_policies is not None:
            require_catalog_document_current(
                root,
                self.release_policies,
                label="Release assurance policy catalog",
            )
        if self.team_policy is not None:
            require_governance_document_current(root, self.team_policy.source)


def capture_release_policy_inputs(
    root: Path,
    registry_snapshot: ProjectRegistrySnapshot,
    *,
    capture_team_policy: bool,
) -> ReleasePolicyInputs:
    """Capture assurance and, when approval is present, team policy via one registry."""
    release_policies: CatalogSourceDocument[ReleasePoliciesCatalog] | None = None
    release_policies_issue: str | None = None
    try:
        release_policies = read_catalog_document(
            root,
            registry_snapshot.registry.catalogs.release_policies,
            ReleasePoliciesCatalog,
        )
    except (OSError, UnicodeError, ValueError) as exc:
        release_policies_issue = str(exc)

    team_policy: GovernanceTeamPolicyDocument | None = None
    team_policy_issue: str | None = None
    if capture_team_policy:
        try:
            team_policy = read_governance_team_policy(
                root,
                registry_snapshot.discovery.repository_configuration,
            )
        except (OSError, UnicodeError, ValueError) as exc:
            team_policy_issue = str(exc)

    return ReleasePolicyInputs(
        registry_snapshot=registry_snapshot,
        release_policies=release_policies,
        release_policies_issue=release_policies_issue,
        team_policy_requested=capture_team_policy,
        team_policy=team_policy,
        team_policy_issue=team_policy_issue,
    )
