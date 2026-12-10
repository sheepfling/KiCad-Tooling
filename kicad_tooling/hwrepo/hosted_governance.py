"""Read-only GitHub controls audit with explicit API and team-evidence limits."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from urllib.parse import quote

from pydantic import JsonValue

from .governance_records import (
    read_governance_record_document,
    read_governance_team_policy,
    reviewed_value,
)
from .hosted_governance_api import (
    ApiError,
    ApiObservationCollector,
    AuditStatus,
    BranchProtection,
    BranchRule,
    Facts,
    Repository,
    RepoView,
    governance_check,
    parse_api_model,
    validate_codeowners,
)
from .hosted_governance_models import (
    HostedGovernanceCheck,
    HostedGovernanceInputSource,
    HostedGovernanceReport,
)

"""Read-only GitHub controls audit with explicit API and team-evidence limits."""

REPOSITORY_NAME = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def _branch_rules(
    root: Path,
    repository: str,
    branch: str,
    capture: ApiObservationCollector,
) -> Facts:
    endpoint = f"repos/{repository}/rules/branches/{quote(branch, safe='')}?per_page=100"
    try:
        pages_value: JsonValue = capture.request(root, "api", "--paginate", "--slurp", endpoint)
        if not isinstance(pages_value, list):
            raise ApiError(endpoint, "unexpected paginated rules response")
        pages: list[JsonValue] = pages_value
        values: list[JsonValue] = []
        for page in pages:
            if not isinstance(page, list):
                raise ApiError(endpoint, "unexpected paginated rules response")
            rows: list[JsonValue] = page
            values.extend(rows)
        rules = tuple(parse_api_model(value, BranchRule, endpoint) for value in values)
    except ApiError as exc:
        return Facts(source=endpoint, available=False, error=str(exc))
    pull_rules = [rule for rule in rules if rule.type == "pull_request"]
    status_rules = [rule for rule in rules if rule.type == "required_status_checks"]
    approvals = [
        rule.parameters.required_approving_review_count
        for rule in pull_rules
        if rule.parameters is not None
    ]
    checks = [
        check.context
        for rule in status_rules
        if rule.parameters is not None
        for check in (rule.parameters.required_status_checks or ())
    ]
    incomplete_pull = any(
        rule.parameters is None or rule.parameters.required_approving_review_count is None
        for rule in pull_rules
    )
    incomplete_checks = any(
        rule.parameters is None or rule.parameters.required_status_checks is None
        for rule in status_rules
    )

    def rule_bool(field: str, selected: Iterable[BranchRule]) -> bool | None:
        values = [
            getattr(rule.parameters, field) if rule.parameters is not None else None
            for rule in selected
        ]
        if True in values:
            return True
        return None if None in values else False

    return Facts(
        source=endpoint,
        available=True,
        protected=bool(rules),
        pull_request=bool(pull_rules),
        approvals=None
        if incomplete_pull
        else max((value for value in approvals if value is not None), default=0),
        stale_reviews=rule_bool("dismiss_stale_reviews_on_push", pull_rules),
        code_owner_review=rule_bool("require_code_owner_review", pull_rules),
        up_to_date=rule_bool("strict_required_status_checks_policy", status_rules),
        force_push_blocked=any(rule.type == "non_fast_forward" for rule in rules),
        required_checks=None if incomplete_checks else frozenset(checks),
    )


def _legacy_protection(
    root: Path,
    repository: str,
    branch: str,
    capture: ApiObservationCollector,
) -> Facts:
    endpoint = f"repos/{repository}/branches/{quote(branch, safe='')}/protection"
    try:
        protection = parse_api_model(
            capture.request(root, "api", endpoint), BranchProtection, endpoint
        )
    except ApiError as exc:
        # GitHub can return 404 for either no rule or insufficient Administration:read.
        return Facts(source=endpoint, available=False, error=str(exc))
    review = protection.required_pull_request_reviews
    status = protection.required_status_checks
    return Facts(
        source=endpoint,
        available=True,
        protected=True,
        pull_request=review is not None,
        approvals=(0 if review is None else review.required_approving_review_count),
        stale_reviews=(False if review is None else review.dismiss_stale_reviews),
        code_owner_review=(False if review is None else review.require_code_owner_reviews),
        up_to_date=(False if status is None else status.strict),
        force_push_blocked=(
            None
            if protection.allow_force_pushes is None
            else not protection.allow_force_pushes.enabled
        ),
        required_checks=(
            frozenset()
            if status is None
            else frozenset(
                (
                    *(() if status.contexts is None else status.contexts),
                    *(check.context for check in (status.checks or ())),
                )
            )
        )
        if status is None or status.contexts is not None or status.checks is not None
        else None,
    )


def _combined_bool(rules: Facts, protection: Facts, name: str) -> bool | None:
    values = (getattr(rules, name), getattr(protection, name))
    if True in values:
        return True
    return False if values == (False, False) else None


def _combined_count(rules: Facts, protection: Facts, minimum: int) -> int | None:
    values = (rules.approvals, protection.approvals)
    known = [value for value in values if value is not None]
    if any(value >= minimum for value in known):
        return max(known)
    return max(known) if len(known) == 2 else None


def _overall(
    checks: Sequence[HostedGovernanceCheck],
) -> AuditStatus:
    if any(check.status == "NEEDS_SETUP" for check in checks):
        return "NEEDS_SETUP"
    if any(check.status == "UNKNOWN" for check in checks):
        return "UNKNOWN"
    return "PASS"


def _setting(
    id: str, expected: str, value: bool | None, source: str, action: str
) -> HostedGovernanceCheck:
    return governance_check(
        id,
        expected,
        "yes" if value is True else "no" if value is False else "API evidence incomplete",
        "PASS" if value is True else "NEEDS_SETUP" if value is False else "UNKNOWN",
        source,
        None if value is True else action,
    )


def audit(
    root: Path, repository: str | None = None, record_path: str | None = None
) -> HostedGovernanceReport:
    """Compare live default-branch controls with local policy; never mutate GitHub."""
    root = root.resolve()
    capture = ApiObservationCollector()
    authored_sources: list[HostedGovernanceInputSource] = []
    try:
        policy_document = read_governance_team_policy(root)
        authored_sources.append(
            HostedGovernanceInputSource(
                id="TEAM_POLICY",
                path=policy_document.source.path,
                sha256=policy_document.source.sha256,
            )
        )
        policy = policy_document.value
        record_document = None
        if record_path is not None:
            record_document = read_governance_record_document(root, record_path)
            authored_sources.append(
                HostedGovernanceInputSource(
                    id="GOVERNANCE_RECORD",
                    path=record_document.source.path,
                    sha256=record_document.source.sha256,
                )
            )
        record = None if record_document is None else record_document.value
    except (OSError, ValueError) as exc:
        return HostedGovernanceReport(
            status="NEEDS_SETUP",
            hosted_controls_status="NEEDS_SETUP",
            api_capture=capture.snapshot(),
            authored_sources=tuple(authored_sources),
            checks=(
                governance_check(
                    "local_policy",
                    "Readable team policy and optional governance record",
                    str(exc),
                    "NEEDS_SETUP",
                    None,
                    "Repair the named local policy or governance record.",
                ),
            ),
        )
    if repository is None:
        try:
            view = parse_api_model(
                capture.request(root, "repo", "view", "--json", "nameWithOwner"),
                RepoView,
                "gh repo view",
            )
            repository = view.nameWithOwner
        except ApiError as exc:
            return HostedGovernanceReport(
                status="UNKNOWN",
                hosted_controls_status="UNKNOWN",
                api_capture=capture.snapshot(),
                authored_sources=tuple(authored_sources),
                checks=(
                    governance_check(
                        "repository_api",
                        "Readable GitHub repository",
                        str(exc),
                        "UNKNOWN",
                        "gh repo view",
                        "Authenticate gh or pass --repo OWNER/REPO.",
                    ),
                ),
            )
    if not REPOSITORY_NAME.fullmatch(repository):
        return HostedGovernanceReport(
            status="NEEDS_SETUP",
            hosted_controls_status="NEEDS_SETUP",
            repository=repository,
            api_capture=capture.snapshot(),
            authored_sources=tuple(authored_sources),
            checks=(
                governance_check(
                    "repository_name",
                    "OWNER/REPO",
                    repository,
                    "NEEDS_SETUP",
                    None,
                    "Pass --repo OWNER/REPO.",
                ),
            ),
        )
    endpoint = f"repos/{repository}"
    try:
        metadata = parse_api_model(capture.request(root, "api", endpoint), Repository, endpoint)
    except ApiError as exc:
        return HostedGovernanceReport(
            status="UNKNOWN",
            hosted_controls_status="UNKNOWN",
            repository=repository,
            api_capture=capture.snapshot(),
            authored_sources=tuple(authored_sources),
            checks=(
                governance_check(
                    "repository_api",
                    "Readable GitHub repository",
                    str(exc),
                    "UNKNOWN",
                    endpoint,
                    "Check gh authentication and repository access.",
                ),
            ),
        )
    repository = metadata.full_name
    branch = metadata.default_branch
    rules = _branch_rules(root, repository, branch, capture)
    protection = _legacy_protection(root, repository, branch, capture)
    source = f"{rules.source}; {protection.source}"
    checks: list[HostedGovernanceCheck] = [
        governance_check(
            "default_branch", "GitHub default branch identified", branch, "PASS", endpoint
        ),
        _setting(
            "branch_protected",
            "Active branch rules or legacy protection",
            _combined_bool(rules, protection, "protected"),
            source,
            "Configure protection for the default branch; grant Administration:read if legacy settings are hidden.",
        ),
        _setting(
            "pull_requests_required",
            "Pull requests required for covered actors",
            _combined_bool(rules, protection, "pull_request"),
            source,
            "Require pull requests for the default branch.",
        ),
    ]
    required = tuple(
        dict.fromkeys(
            (
                *policy.required_status_checks,
                *(() if record is None else record.required_status_checks),
            )
        )
    )
    known_checks: set[str] = set()
    for observed_checks in (rules.required_checks, protection.required_checks):
        if observed_checks is not None:
            known_checks.update(observed_checks)
    missing_checks = sorted(set(required) - known_checks)
    checks_complete = rules.required_checks is not None and protection.required_checks is not None
    checks.append(
        governance_check(
            "required_checks",
            ", ".join(required),
            ", ".join(sorted(known_checks)) or "none observed",
            "PASS" if not missing_checks else "NEEDS_SETUP" if checks_complete else "UNKNOWN",
            source,
            None
            if not missing_checks
            else f"Require exact check name(s): {', '.join(missing_checks)}.",
        )
    )
    approval_minimum = 1 if policy.independent_review else 0
    approval_count = _combined_count(rules, protection, approval_minimum)
    checks.append(
        governance_check(
            "approvals",
            f"At least {approval_minimum} approval(s) per pull request",
            str(approval_count) if approval_count is not None else "API evidence incomplete",
            "PASS"
            if approval_count is not None and approval_count >= approval_minimum
            else "NEEDS_SETUP"
            if approval_count is not None
            else "UNKNOWN",
            source,
            None
            if approval_count is not None and approval_count >= approval_minimum
            else "Set the required approval count; verify independent reviewers can approve.",
        )
    )
    if policy.independent_review:
        checks.append(
            _setting(
                "dismiss_stale_reviews",
                "Dismiss stale approvals on push",
                _combined_bool(rules, protection, "stale_reviews"),
                source,
                "Enable dismissal of stale approvals.",
            )
        )
    checks.append(
        _setting(
            "up_to_date",
            "Required checks use the latest target branch",
            _combined_bool(rules, protection, "up_to_date"),
            source,
            "Enable strict, up-to-date required checks.",
        )
    )
    checks.append(
        _setting(
            "force_push_blocked",
            "Force pushes blocked for covered actors",
            _combined_bool(rules, protection, "force_push_blocked"),
            source,
            "Disallow force pushes on the default branch.",
        )
    )
    codeowners, owners = validate_codeowners(root, repository, branch, capture)
    checks.append(codeowners)
    checks.append(
        _setting(
            "code_owner_review",
            "Require code-owner review",
            _combined_bool(rules, protection, "code_owner_review"),
            source,
            "Require code-owner review after populating CODEOWNERS.",
        )
    )
    if record is not None:
        checks.append(
            governance_check(
                "governance_branch",
                "Governance record matches the hosted default branch",
                record.branch,
                "PASS" if record.branch == branch else "NEEDS_SETUP",
                record_path,
                None
                if record.branch == branch
                else "Update the governance record or the hosted default branch.",
            )
        )
    declared_people = (
        () if record is None else (*record.authors, *record.reviewers, *record.integrators)
    )
    role_groups = (
        ()
        if record is None
        else (
            ("authors", record.authors),
            ("reviewers", record.reviewers),
            ("integrators", record.integrators),
        )
    )
    missing_roles = tuple(role for role, people in role_groups if not people)
    record_needs_setup = record is not None and (
        bool(missing_roles)
        or len({person.casefold() for person in declared_people}) < policy.minimum_actors
        or any(not reviewed_value(person) for person in declared_people)
        or (
            policy.independent_review
            and bool(
                {person.casefold() for person in record.authors}
                & {person.casefold() for person in record.reviewers}
            )
        )
    )
    if missing_roles:
        identity_observed = f"Governance record is missing {', '.join(missing_roles)}"
        identity_action = f"Assign and review at least one {', '.join(missing_roles)} role in the governance record."
    elif record_needs_setup:
        identity_observed = "Governance record has placeholders or insufficient independent actors"
        identity_action = (
            "Replace governance-record placeholders with independently reviewed actors."
        )
    else:
        identity_observed = (
            f"{len(owners)} CODEOWNERS owner(s), {len(declared_people)} declared role(s); "
            "live permissions and team rehearsal unverified"
        )
        identity_action = (
            "Confirm real users/teams have write and review rights, inspect bypass actors, "
            "and rehearse approvals, rejected checks, and access revocation."
        )
    checks.append(
        governance_check(
            "team_identities",
            f"At least {policy.minimum_actors} real actors and rehearsed review/merge permissions",
            identity_observed,
            "NEEDS_SETUP" if record_needs_setup else "UNKNOWN",
            record_path,
            identity_action,
        )
    )
    hosted_controls_status = _overall([check for check in checks if check.id != "team_identities"])
    status = _overall(checks)
    return HostedGovernanceReport(
        api_capture=capture.snapshot(),
        authored_sources=tuple(authored_sources),
        repository=repository,
        default_branch=branch,
        required_status_checks=required,
        hosted_controls_status=hosted_controls_status,
        status=status,
        checks=tuple(checks),
        next_actions=tuple(
            dict.fromkeys(check.next_action for check in checks if check.next_action)
        ),
    )
