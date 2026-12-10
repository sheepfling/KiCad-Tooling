"""Read-only GitHub API capture and CODEOWNERS validation."""

from __future__ import annotations

import base64
import json
import re
import subprocess
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Literal, TypeVar
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

from .content_digest import digest_bytes
from .contracts import parse_json_value
from .hosted_governance_models import (
    HostedApiCapture,
    HostedApiObservation,
    HostedGovernanceCheck,
)

OWNER_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

OWNER_HANDLE = re.compile(r"^@[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)?$")

CODEOWNERS_PATHS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")

AuditStatus = Literal["PASS", "NEEDS_SETUP", "UNKNOWN"]


@dataclass(frozen=True, slots=True)
class ApiError(Exception):
    endpoint: str
    detail: str
    status_code: int | None = None

    def __str__(self) -> str:
        return f"{self.endpoint}: {self.detail}"


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)


TApiModel = TypeVar("TApiModel", bound=ApiModel)


class RepoView(ApiModel):
    nameWithOwner: str


class Repository(ApiModel):
    full_name: str
    default_branch: str


class RequiredCheck(ApiModel):
    context: str


class RuleParameters(ApiModel):
    required_status_checks: list[RequiredCheck] | None = None
    strict_required_status_checks_policy: bool | None = None
    required_approving_review_count: int | None = None
    dismiss_stale_reviews_on_push: bool | None = None
    require_code_owner_review: bool | None = None


class BranchRule(ApiModel):
    type: str
    parameters: RuleParameters | None = None


class ReviewProtection(ApiModel):
    required_approving_review_count: int | None = None
    dismiss_stale_reviews: bool | None = None
    require_code_owner_reviews: bool | None = None


class StatusProtection(ApiModel):
    strict: bool | None = None
    contexts: list[str] | None = None
    checks: list[RequiredCheck] | None = None


class EnabledValue(ApiModel):
    enabled: bool


class BranchProtection(ApiModel):
    required_pull_request_reviews: ReviewProtection | None = None
    required_status_checks: StatusProtection | None = None
    allow_force_pushes: EnabledValue | None = None


class RepositoryContent(ApiModel):
    type: str
    encoding: str | None = None
    content: str | None = None
    size: int | None = None


class CodeownersError(ApiModel):
    line: int
    kind: str


class CodeownersErrors(ApiModel):
    errors: list[CodeownersError]


@dataclass(frozen=True, slots=True)
class Facts:
    source: str
    available: bool
    protected: bool | None = None
    pull_request: bool | None = None
    approvals: int | None = None
    stale_reviews: bool | None = None
    code_owner_review: bool | None = None
    up_to_date: bool | None = None
    force_push_blocked: bool | None = None
    required_checks: frozenset[str] | None = None
    error: str | None = None


@dataclass(slots=True)
class ApiObservationCollector:
    """Capture GitHub read responses with their observed endpoints and timings."""

    observations: list[HostedApiObservation] = field(default_factory=list[HostedApiObservation])
    _clock_started_utc: datetime = field(init=False)
    _clock_started_monotonic: float = field(init=False)

    def __post_init__(self) -> None:
        self._clock_started_utc = datetime.now(UTC)
        self._clock_started_monotonic = time.monotonic()

    def request(self, root: Path, *args: str) -> JsonValue:
        endpoint = " ".join(args)
        started_monotonic = time.monotonic()
        started_utc = self._utc_at(started_monotonic)
        try:
            payload = _gh(root, *args)
        except ApiError as exc:
            self._record_failure(exc, started_utc)
            raise
        try:
            canonical_payload = json.dumps(
                payload,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, UnicodeError) as exc:
            failure = ApiError(endpoint, f"invalid JSON value: {exc}")
            self._record_failure(failure, started_utc)
            raise failure from exc
        self.observations.append(
            HostedApiObservation(
                sequence=len(self.observations) + 1,
                endpoint=endpoint,
                status="RECEIVED",
                started_utc=started_utc,
                completed_utc=self._utc_at(time.monotonic()),
                payload_sha256=digest_bytes(canonical_payload),
            )
        )
        return payload

    def snapshot(self) -> HostedApiCapture:
        observations = tuple(self.observations)
        return HostedApiCapture(
            observations=observations,
            started_utc=None if not observations else observations[0].started_utc,
            completed_utc=None if not observations else observations[-1].completed_utc,
        )

    def _record_failure(
        self,
        error: ApiError,
        started_utc: datetime,
    ) -> None:
        self.observations.append(
            HostedApiObservation(
                sequence=len(self.observations) + 1,
                endpoint=error.endpoint,
                status="UNAVAILABLE",
                started_utc=started_utc,
                completed_utc=self._utc_at(time.monotonic()),
                failure_sha256=digest_bytes(str(error).encode("utf-8", errors="replace")),
                http_status_code=error.status_code,
            )
        )

    def _utc_at(self, monotonic_time: float) -> datetime:
        return self._clock_started_utc + timedelta(
            seconds=monotonic_time - self._clock_started_monotonic
        )


def _gh(root: Path, *args: str) -> JsonValue:
    """Run only read operations; never include tokens or mutation verbs in argv."""
    command = ("gh", *args)
    endpoint = " ".join(args)
    if args != ("repo", "view", "--json", "nameWithOwner") and not (
        args
        and args[0] == "api"
        and PurePosixPath(args[-1]).parts[:1] == ("repos",)
        and len(PurePosixPath(args[-1]).parts) > 1
        and all(option in {"--paginate", "--slurp"} for option in args[1:-1])
    ):
        raise ApiError(endpoint, "Only read-only repository queries are supported")
    try:
        result = subprocess.run(
            command, cwd=root, capture_output=True, text=True, check=False, timeout=25
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ApiError(endpoint, str(exc)) from exc
    if result.returncode:
        detail = (
            result.stderr.strip().splitlines()[-1]
            if result.stderr.strip()
            else "gh returned an error"
        )
        match = re.search(r"HTTP (\d{3})", result.stderr)
        raise ApiError(endpoint, detail, int(match.group(1)) if match else None)
    try:
        return parse_json_value(result.stdout)
    except ValueError as exc:
        raise ApiError(endpoint, f"invalid JSON: {exc}") from exc


def parse_api_model(value: JsonValue, kind: type[TApiModel], source: str) -> TApiModel:
    """Validate one JSON response as a strict hosted-governance API model."""
    try:
        return kind.model_validate(value, strict=True)
    except ValidationError as exc:
        raise ApiError(source, f"unexpected API response: {exc.errors()[0]['msg']}") from exc


def governance_check(
    id: str,
    expected: str,
    observed: str,
    status: AuditStatus,
    source: str | None,
    next_action: str | None = None,
) -> HostedGovernanceCheck:
    """Build one typed hosted-governance check result."""
    return HostedGovernanceCheck(
        id=id,
        expected=expected,
        observed=observed,
        status=status,
        source=source,
        next_action=next_action,
    )


def validate_codeowners(
    root: Path,
    repository: str,
    branch: str,
    capture: ApiObservationCollector,
) -> tuple[HostedGovernanceCheck, tuple[str, ...]]:
    """Validate the active CODEOWNERS file and return its reviewed owner set."""
    ref = quote(branch, safe="")
    for path in CODEOWNERS_PATHS:
        endpoint = f"repos/{repository}/contents/{path}?ref={ref}"
        try:
            item = parse_api_model(
                capture.request(root, "api", endpoint), RepositoryContent, endpoint
            )
        except ApiError as exc:
            if exc.status_code == 404:
                continue
            # An unreadable higher-priority file could override any lower-priority one.
            return governance_check(
                "codeowners_file",
                "Active CODEOWNERS on default branch",
                str(exc),
                "UNKNOWN",
                endpoint,
                "Grant Contents:read or inspect the default branch directly.",
            ), ()
        if item.size is not None and item.size >= 3 * 1024 * 1024:
            return governance_check(
                "codeowners_file",
                "Active CODEOWNERS on default branch",
                f"{path} exceeds GitHub's 3 MB loading limit",
                "NEEDS_SETUP",
                endpoint,
                "Reduce CODEOWNERS below 3 MB.",
            ), ()
        if item.type != "file" or item.encoding != "base64" or item.content is None:
            return governance_check(
                "codeowners_file",
                "Active CODEOWNERS on default branch",
                f"{path} could not be decoded",
                "UNKNOWN",
                endpoint,
                "Inspect CODEOWNERS on the default branch.",
            ), ()
        try:
            lines = (
                base64.b64decode("".join(item.content.split()), validate=True)
                .decode("utf-8")
                .splitlines()
            )
        except (ValueError, UnicodeError) as exc:
            return governance_check(
                "codeowners_file",
                "Active CODEOWNERS on default branch",
                f"{path}: {exc}",
                "UNKNOWN",
                endpoint,
                "Repair or inspect CODEOWNERS encoding.",
            ), ()
        owners_set: set[str] = set()
        for number, line in enumerate(lines, 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            fields = line.split()
            if len(fields) < 2 or any(
                not (OWNER_HANDLE.fullmatch(owner) or OWNER_EMAIL.fullmatch(owner))
                for owner in fields[1:]
            ):
                return governance_check(
                    "codeowners_file",
                    "Active CODEOWNERS on default branch",
                    f"{path} line {number} has a missing or malformed owner entry",
                    "NEEDS_SETUP",
                    endpoint,
                    "Repair the named CODEOWNERS entry and rerun the audit.",
                ), ()
            owners_set.update(fields[1:])
        owners = tuple(sorted(owners_set))
        if not owners or any(
            "YOUR-" in owner.upper() or "REPLACE" in owner.upper() for owner in owners
        ):
            return governance_check(
                "codeowners_file",
                "Active CODEOWNERS on default branch",
                f"{path} has no reviewed owner entries",
                "NEEDS_SETUP",
                endpoint,
                "Populate CODEOWNERS with real user or team handles.",
            ), owners
        errors_endpoint = f"repos/{repository}/codeowners/errors?ref={ref}"
        try:
            errors = parse_api_model(
                capture.request(root, "api", errors_endpoint), CodeownersErrors, errors_endpoint
            )
        except ApiError as exc:
            return governance_check(
                "codeowners_file",
                "Active CODEOWNERS on default branch",
                f"Cannot verify CODEOWNERS syntax: {exc}",
                "UNKNOWN",
                errors_endpoint,
                "Grant Contents:read or inspect GitHub's CODEOWNERS errors on the default branch.",
            ), ()
        if errors.errors:
            examples = ", ".join(f"line {error.line}: {error.kind}" for error in errors.errors[:3])
            return governance_check(
                "codeowners_file",
                "Active CODEOWNERS on default branch",
                f"{path} has {len(errors.errors)} GitHub CODEOWNERS error(s): {examples}",
                "NEEDS_SETUP",
                errors_endpoint,
                "Repair GitHub's reported CODEOWNERS errors and rerun the audit.",
            ), ()
        return governance_check(
            "codeowners_file",
            "Active CODEOWNERS on default branch",
            f"{path} declares {len(owners)} owner entry/entries; GitHub reports no syntax errors",
            "PASS",
            f"{endpoint}; {errors_endpoint}",
        ), owners
    # A successful root listing establishes Contents:read before interpreting 404s as absence.
    endpoint = f"repos/{repository}/contents?ref={ref}"
    try:
        listing: JsonValue = capture.request(root, "api", endpoint)
        if not isinstance(listing, list):
            raise ApiError(endpoint, "unexpected contents listing")
    except ApiError as exc:
        return governance_check(
            "codeowners_file",
            "Active CODEOWNERS on default branch",
            str(exc),
            "UNKNOWN",
            endpoint,
            "Grant Contents:read or inspect the default branch directly.",
        ), ()
    return governance_check(
        "codeowners_file",
        "Active CODEOWNERS on default branch",
        "No CODEOWNERS in .github/, root, or docs/",
        "NEEDS_SETUP",
        endpoint,
        "Add CODEOWNERS with real reviewers before requiring owner review.",
    ), ()
