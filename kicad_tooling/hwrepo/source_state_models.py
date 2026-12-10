"""Typed source identity observed from a repository checkout."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Annotated, Protocol, Self, TypeAlias, TypeVar, cast

from pydantic import Field, PlainSerializer, model_validator

from .model_primitives import (
    Digest,
    GitCommit,
    NonEmptyText,
    NonNegativeCount,
    RepositoryPath,
    StrictModel,
)

PathDigestInventory: TypeAlias = Mapping[RepositoryPath, Digest]
SourceHashInventory: TypeAlias = PathDigestInventory
SourcePreconditionInventory: TypeAlias = Mapping[RepositoryPath, Digest | None]


class SourceHashComparisonMode(StrEnum):
    """Policy for comparing a recorded source map with current project bytes."""

    EXACT_INVENTORY = "EXACT_INVENTORY"
    EXPECTED_PATHS = "EXPECTED_PATHS"


class SourceInventoryFreshnessStatus(StrEnum):
    """Whether recorded source evidence still matches or can be checked."""

    CURRENT = "CURRENT"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"


class SourceInventoryFreshnessReason(StrEnum):
    """Concrete cause when a source inventory is not current."""

    EXACT_INVENTORY_DIFFERS = "EXACT_INVENTORY_DIFFERS"
    SOURCE_CHANGED_OR_MISSING = "SOURCE_CHANGED_OR_MISSING"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"


class SourceStateCaptureStatus(StrEnum):
    """Whether repository identity was captured, invalid, or unavailable."""

    CAPTURED = "CAPTURED"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"


class SourceStateCaptureComparisonStatus(StrEnum):
    """Outcome of comparing two repository identity captures."""

    STABLE = "STABLE"
    CHANGED = "CHANGED"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"


class CheckoutInputCaptureStatus(StrEnum):
    """Whether a full checkout-input inventory was captured or why it failed."""

    CAPTURED = "CAPTURED"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"


class CheckoutInputCaptureComparisonStatus(StrEnum):
    """Outcome of comparing full checkout-input inventories around an operation."""

    STABLE = "STABLE"
    CHANGED = "CHANGED"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"


def _source_state_capture_comparison_status(
    before: SourceStateCaptureResult,
    after: SourceStateCaptureResult,
) -> SourceStateCaptureComparisonStatus:
    if (
        before.status == SourceStateCaptureStatus.INVALID
        or after.status == SourceStateCaptureStatus.INVALID
    ):
        return SourceStateCaptureComparisonStatus.INVALID
    if (
        before.status == SourceStateCaptureStatus.UNAVAILABLE
        or after.status == SourceStateCaptureStatus.UNAVAILABLE
    ):
        return SourceStateCaptureComparisonStatus.UNAVAILABLE
    if before.source != after.source:
        return SourceStateCaptureComparisonStatus.CHANGED
    return SourceStateCaptureComparisonStatus.STABLE


@dataclass(frozen=True, slots=True)
class SourceInventoryFreshnessResult:
    """Typed result of comparing recorded and current source inventories."""

    status: SourceInventoryFreshnessStatus
    reason: SourceInventoryFreshnessReason | None = None
    path: RepositoryPath | None = None

    def __post_init__(self) -> None:
        if self.status == SourceInventoryFreshnessStatus.CURRENT:
            if self.reason is not None or self.path is not None:
                raise ValueError("Current source inventory results cannot carry an issue")
        elif self.reason == SourceInventoryFreshnessReason.EXACT_INVENTORY_DIFFERS:
            if self.status != SourceInventoryFreshnessStatus.STALE or self.path is not None:
                raise ValueError("Exact inventory differences are stale and have no single path")
        elif self.reason == SourceInventoryFreshnessReason.SOURCE_CHANGED_OR_MISSING:
            if self.status != SourceInventoryFreshnessStatus.STALE or self.path is None:
                raise ValueError("Changed or missing source results require a path and stale state")
        elif self.reason == SourceInventoryFreshnessReason.SOURCE_UNAVAILABLE:
            if self.status != SourceInventoryFreshnessStatus.UNAVAILABLE or self.path is None:
                raise ValueError("Unavailable source results require a path and unavailable state")
        else:
            raise ValueError("Non-current source inventory results require a concrete reason")

    @property
    def is_current(self) -> bool:
        return self.status == SourceInventoryFreshnessStatus.CURRENT

    @property
    def message(self) -> str | None:
        if self.reason == SourceInventoryFreshnessReason.EXACT_INVENTORY_DIFFERS:
            return "Declared source inventory differs from the current project source."
        if self.reason == SourceInventoryFreshnessReason.SOURCE_CHANGED_OR_MISSING:
            return f"Source or input changed or is missing: {self.path}"
        if self.reason == SourceInventoryFreshnessReason.SOURCE_UNAVAILABLE:
            return f"Source or input is unavailable: {self.path}"
        return None


class SourceInventoryFreshnessRecord(StrictModel):
    """Persist one source freshness result without collapsing its failure state."""

    status: SourceInventoryFreshnessStatus
    reason: SourceInventoryFreshnessReason | None = None
    path: RepositoryPath | None = None

    @model_validator(mode="after")
    def validate_result(self) -> Self:
        SourceInventoryFreshnessResult(self.status, self.reason, self.path)
        return self

    @classmethod
    def from_result(cls, result: SourceInventoryFreshnessResult) -> Self:
        """Copy a validated comparison into its JSON-serializable record."""
        return cls(status=result.status, reason=result.reason, path=result.path)

    @property
    def is_current(self) -> bool:
        return self.status is SourceInventoryFreshnessStatus.CURRENT


@dataclass(frozen=True, slots=True)
class CurrentProjectSourceIdentity:
    """Captured project source hashes paired with the selected manifest identity."""

    source_hashes: SourceHashInventory
    project_manifest_sha256: Digest

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))


class _SourceIndexFields(Protocol):
    preconditions: SourcePreconditionInventory
    after_hashes: PathDigestInventory


_SourceIndexFieldsT = TypeVar("_SourceIndexFieldsT", bound=_SourceIndexFields)


class _SourceArtifactHashIndexes(Protocol):
    source_hashes: PathDigestInventory
    artifacts_sha256: PathDigestInventory


_SourceArtifactHashIndexesT = TypeVar(
    "_SourceArtifactHashIndexesT", bound=_SourceArtifactHashIndexes
)


class _VariantSourceArtifactHashIndexes(Protocol):
    source_hashes: PathDigestInventory
    variant_evidence_sha256: PathDigestInventory
    artifacts_sha256: PathDigestInventory


_VariantSourceArtifactHashIndexesT = TypeVar(
    "_VariantSourceArtifactHashIndexesT", bound=_VariantSourceArtifactHashIndexes
)


def freeze_source_index_mappings(value: _SourceIndexFieldsT) -> _SourceIndexFieldsT:
    """Copy source-index mappings into read-only views on plan models."""
    object.__setattr__(
        value,
        "preconditions",
        freeze_source_precondition_inventory(value.preconditions),
    )
    object.__setattr__(value, "after_hashes", freeze_path_digest_inventory(value.after_hashes))
    return value


def freeze_source_precondition_inventory(
    value: SourcePreconditionInventory,
) -> SourcePreconditionInventory:
    """Copy path-to-digest-or-absence preconditions into a read-only view."""
    return MappingProxyType(dict(value))


def freeze_path_digest_inventory(value: PathDigestInventory) -> PathDigestInventory:
    """Copy a path-to-digest inventory into a read-only view."""
    return MappingProxyType(dict(value))


def freeze_source_artifact_hash_indexes(
    value: _SourceArtifactHashIndexesT,
) -> _SourceArtifactHashIndexesT:
    """Copy and freeze a report's source and artifact digest indexes."""
    object.__setattr__(value, "source_hashes", freeze_path_digest_inventory(value.source_hashes))
    object.__setattr__(
        value, "artifacts_sha256", freeze_path_digest_inventory(value.artifacts_sha256)
    )
    return value


def freeze_variant_source_artifact_hash_indexes(
    value: _VariantSourceArtifactHashIndexesT,
) -> _VariantSourceArtifactHashIndexesT:
    """Copy and freeze a report's source, variant, and artifact digest indexes."""
    object.__setattr__(value, "source_hashes", freeze_path_digest_inventory(value.source_hashes))
    object.__setattr__(
        value,
        "variant_evidence_sha256",
        freeze_path_digest_inventory(value.variant_evidence_sha256),
    )
    object.__setattr__(
        value, "artifacts_sha256", freeze_path_digest_inventory(value.artifacts_sha256)
    )
    return value


class SourceIndexPlan(StrictModel):
    """Shared in-memory immutability contract for source-edit plan models."""

    @model_validator(mode="after")
    def freeze_source_index_maps(self) -> Self:
        return cast(
            Self,
            freeze_source_index_mappings(cast(_SourceIndexFields, self)),
        )


def serialize_path_digest_inventory(value: PathDigestInventory) -> dict[RepositoryPath, Digest]:
    return dict(value)


def serialize_source_precondition_inventory(
    value: SourcePreconditionInventory,
) -> dict[RepositoryPath, Digest | None]:
    return dict(value)


SerializedPathDigestInventory: TypeAlias = Annotated[
    PathDigestInventory,
    PlainSerializer(
        serialize_path_digest_inventory,
        return_type=dict[RepositoryPath, Digest],
        when_used="always",
    ),
]


class SourceInventoryComparisonBasis(StrictModel):
    """Retain the path hashes and availability states used by a freshness comparison."""

    mode: SourceHashComparisonMode
    expected_hashes: SerializedPathDigestInventory
    observed_hashes: SerializedPathDigestInventory
    missing_paths: tuple[RepositoryPath, ...] = ()
    unavailable_paths: tuple[RepositoryPath, ...] = ()

    @model_validator(mode="after")
    def freeze_and_validate_comparison(self) -> Self:
        object.__setattr__(
            self, "expected_hashes", freeze_path_digest_inventory(self.expected_hashes)
        )
        object.__setattr__(
            self, "observed_hashes", freeze_path_digest_inventory(self.observed_hashes)
        )
        missing = set(self.missing_paths)
        unavailable = set(self.unavailable_paths)
        observed = set(self.observed_hashes)
        expected = set(self.expected_hashes)
        if len(missing) != len(self.missing_paths):
            raise ValueError("Source comparison cannot repeat missing paths")
        if len(unavailable) != len(self.unavailable_paths):
            raise ValueError("Source comparison cannot repeat unavailable paths")
        if missing & unavailable or missing & observed or unavailable & observed:
            raise ValueError("Source comparison path states must be disjoint")
        if self.mode is SourceHashComparisonMode.EXPECTED_PATHS:
            if observed - expected:
                raise ValueError("Expected-path comparison cannot observe unrequested paths")
            if expected != observed | missing | unavailable:
                raise ValueError("Expected-path comparison must retain every requested path state")
        elif missing or unavailable:
            raise ValueError("Exact inventory comparison cannot carry per-path read failures")
        return self

    def freshness_result(self) -> SourceInventoryFreshnessResult:
        """Replay the original freshness outcome from its retained comparison basis."""
        if self.mode is SourceHashComparisonMode.EXACT_INVENTORY and dict(
            self.expected_hashes
        ) != dict(self.observed_hashes):
            return SourceInventoryFreshnessResult(
                SourceInventoryFreshnessStatus.STALE,
                SourceInventoryFreshnessReason.EXACT_INVENTORY_DIFFERS,
            )
        if self.mode is SourceHashComparisonMode.EXPECTED_PATHS:
            missing = set(self.missing_paths)
            unavailable = set(self.unavailable_paths)
            for path, expected in self.expected_hashes.items():
                if path in unavailable:
                    return SourceInventoryFreshnessResult(
                        SourceInventoryFreshnessStatus.UNAVAILABLE,
                        SourceInventoryFreshnessReason.SOURCE_UNAVAILABLE,
                        path,
                    )
                observed = self.observed_hashes.get(path)
                if path in missing or observed != expected:
                    return SourceInventoryFreshnessResult(
                        SourceInventoryFreshnessStatus.STALE,
                        SourceInventoryFreshnessReason.SOURCE_CHANGED_OR_MISSING,
                        path,
                    )
        return SourceInventoryFreshnessResult(SourceInventoryFreshnessStatus.CURRENT)

    def freshness_record(self) -> SourceInventoryFreshnessRecord:
        """Return the JSON-serializable outcome replayed from this basis."""
        return SourceInventoryFreshnessRecord.from_result(self.freshness_result())


SerializedSourcePreconditionInventory: TypeAlias = Annotated[
    SourcePreconditionInventory,
    PlainSerializer(
        serialize_source_precondition_inventory,
        return_type=dict[RepositoryPath, Digest | None],
        when_used="always",
    ),
]


class SourceState(StrictModel):
    """Observed Git identity and source bytes, never a caller-supplied assertion."""

    commit: GitCommit | None = None
    clean: bool = False
    files_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_file_hashes(self) -> SourceState:
        object.__setattr__(self, "files_sha256", freeze_path_digest_inventory(self.files_sha256))
        return self


class SourceStateCaptureResult(StrictModel):
    """Observed source identity or the typed reason capture could not complete."""

    status: SourceStateCaptureStatus
    source: SourceState | None = None
    error_type: str | None = None
    detail: str | None = None

    @model_validator(mode="after")
    def valid_capture_shape(self) -> SourceStateCaptureResult:
        if self.status == SourceStateCaptureStatus.CAPTURED:
            if self.source is None or self.error_type is not None or self.detail is not None:
                raise ValueError("Captured source state requires only a source identity")
        elif self.source is not None or not self.error_type or not self.detail:
            raise ValueError("Failed source capture requires a failure type and detail")
        return self

    @property
    def failure(self) -> str | None:
        """Describe an inspection failure without treating it as dirty source."""
        if self.status == SourceStateCaptureStatus.CAPTURED:
            return None
        return f"{self.status.value.lower()} source capture ({self.error_type}): {self.detail}"


class SourceStateCaptureComparison(StrictModel):
    """Typed comparison of source identity observations at two operation boundaries."""

    before: SourceStateCaptureResult
    after: SourceStateCaptureResult
    status: SourceStateCaptureComparisonStatus

    @classmethod
    def from_results(
        cls,
        before: SourceStateCaptureResult,
        after: SourceStateCaptureResult,
    ) -> SourceStateCaptureComparison:
        return cls(
            before=before,
            after=after,
            status=_source_state_capture_comparison_status(before, after),
        )

    @model_validator(mode="after")
    def status_matches_observations(self) -> SourceStateCaptureComparison:
        expected = _source_state_capture_comparison_status(self.before, self.after)
        if self.status != expected:
            raise ValueError("Source capture comparison status differs from its observations")
        return self


def _checkout_input_capture_comparison_status(
    before: CheckoutInputCaptureResult,
    after: CheckoutInputCaptureResult,
) -> CheckoutInputCaptureComparisonStatus:
    if (
        before.status == CheckoutInputCaptureStatus.INVALID
        or after.status == CheckoutInputCaptureStatus.INVALID
    ):
        return CheckoutInputCaptureComparisonStatus.INVALID
    if (
        before.status == CheckoutInputCaptureStatus.UNAVAILABLE
        or after.status == CheckoutInputCaptureStatus.UNAVAILABLE
    ):
        return CheckoutInputCaptureComparisonStatus.UNAVAILABLE
    if before.file_count != after.file_count or before.inventory_sha256 != after.inventory_sha256:
        return CheckoutInputCaptureComparisonStatus.CHANGED
    return CheckoutInputCaptureComparisonStatus.STABLE


class CheckoutInputCaptureResult(StrictModel):
    """Compact identity of one complete non-ephemeral checkout-input inventory."""

    status: CheckoutInputCaptureStatus
    file_count: NonNegativeCount | None = None
    inventory_sha256: Digest | None = None
    error_type: NonEmptyText | None = None
    detail: NonEmptyText | None = None

    @model_validator(mode="after")
    def valid_capture_shape(self) -> CheckoutInputCaptureResult:
        if self.status == CheckoutInputCaptureStatus.CAPTURED:
            if (
                self.file_count is None
                or self.inventory_sha256 is None
                or self.error_type is not None
                or self.detail is not None
            ):
                raise ValueError("Captured checkout input requires its count and inventory digest")
        elif (
            self.file_count is not None
            or self.inventory_sha256 is not None
            or not self.error_type
            or not self.detail
        ):
            raise ValueError("Failed checkout input capture requires only failure details")
        return self

    @property
    def failure(self) -> str | None:
        """Describe an unavailable inventory without calling it source change."""
        if self.status == CheckoutInputCaptureStatus.CAPTURED:
            return None
        return (
            f"{self.status.value.lower()} checkout input capture ({self.error_type}): {self.detail}"
        )


class CheckoutInputCaptureComparison(StrictModel):
    """Typed stability result for the complete checkout inventory around an operation."""

    before: CheckoutInputCaptureResult
    after: CheckoutInputCaptureResult
    status: CheckoutInputCaptureComparisonStatus
    changed_paths: tuple[RepositoryPath, ...] = ()

    @classmethod
    def from_results(
        cls,
        before: CheckoutInputCaptureResult,
        after: CheckoutInputCaptureResult,
        *,
        changed_paths: tuple[RepositoryPath, ...] = (),
    ) -> CheckoutInputCaptureComparison:
        return cls(
            before=before,
            after=after,
            status=_checkout_input_capture_comparison_status(before, after),
            changed_paths=changed_paths,
        )

    @model_validator(mode="after")
    def status_matches_observations(self) -> CheckoutInputCaptureComparison:
        expected = _checkout_input_capture_comparison_status(self.before, self.after)
        if self.status != expected:
            raise ValueError("Checkout-input comparison status differs from its observations")
        if self.changed_paths != tuple(sorted(set(self.changed_paths))):
            raise ValueError("Changed checkout paths must be unique and sorted")
        if self.status == CheckoutInputCaptureComparisonStatus.CHANGED:
            if not self.changed_paths:
                raise ValueError("Changed checkout inputs must identify changed paths")
        elif self.changed_paths:
            raise ValueError("Only changed checkout inputs can list changed paths")
        return self
