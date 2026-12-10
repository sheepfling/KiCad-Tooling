"""Reconcile visible finding dispositions with report-level policy evidence."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .design_lint_catalog_policy_validation import validate_active_rule_overrides
from .design_lint_finding_identity import finding_fingerprint
from .design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from .design_lint_rule_models import DesignLintRuleCatalog
from .design_lint_rule_types import DesignLintRuleId, DesignLintRuleMode
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class ReportPolicySemanticsValidationInput:
    """Policy records and findings retained by one aggregate design-lint report."""

    rule_catalog: DesignLintRuleCatalog | None
    findings: tuple[DesignLintFinding, ...]
    rule_overrides: tuple[DesignLintRuleOverride, ...]
    stale_ignores: tuple[DesignLintIgnore, ...]


@dataclass(frozen=True, slots=True)
class DesignLintReportPolicyIndex:
    """Index only the policy evidence serialized with one restored report.

    An absent catalog intentionally supplies no default modes. This is not a
    view of the current project's policy indexes.
    """

    rule_catalog: DesignLintRuleCatalog | None
    rule_overrides: tuple[DesignLintRuleOverride, ...]
    stale_ignores: tuple[DesignLintIgnore, ...]
    _overrides_by_rule: Mapping[DesignLintRuleId, DesignLintRuleOverride] = field(
        init=False,
        repr=False,
        compare=False,
    )
    _stale_ignores_by_fingerprint: Mapping[Digest, DesignLintIgnore] = field(
        init=False,
        repr=False,
        compare=False,
    )
    _catalog_modes: Mapping[DesignLintRuleId, DesignLintRuleMode] = field(
        init=False,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        if self.rule_catalog is not None:
            validate_active_rule_overrides(
                catalog=self.rule_catalog,
                overrides=self.rule_overrides,
            )
        overrides: dict[DesignLintRuleId, DesignLintRuleOverride] = {}
        for override in self.rule_overrides:
            if override.rule_id in overrides:
                raise ValueError(f"Design-lint report repeats rule override {override.rule_id}")
            overrides[override.rule_id] = override

        stale_ignores: dict[Digest, DesignLintIgnore] = {}
        for ignore in self.stale_ignores:
            if ignore.fingerprint in stale_ignores:
                raise ValueError(f"Design-lint report repeats stale ignore {ignore.fingerprint}")
            stale_ignores[ignore.fingerprint] = ignore

        catalog_modes = (
            {}
            if self.rule_catalog is None
            else {rule.rule_id: rule.default_mode for rule in self.rule_catalog.rules}
        )
        object.__setattr__(self, "_overrides_by_rule", MappingProxyType(overrides))
        object.__setattr__(
            self,
            "_stale_ignores_by_fingerprint",
            MappingProxyType(stale_ignores),
        )
        object.__setattr__(self, "_catalog_modes", MappingProxyType(catalog_modes))

    def override_for(self, rule_id: DesignLintRuleId) -> DesignLintRuleOverride | None:
        """Return the report-retained override for a rule, if present."""
        return self._overrides_by_rule.get(rule_id)

    def stale_ignore_for(self, fingerprint: Digest) -> DesignLintIgnore | None:
        """Return a report-retained stale ignore for an exact fingerprint."""
        return self._stale_ignores_by_fingerprint.get(fingerprint)

    def expected_mode_for(self, rule_id: DesignLintRuleId) -> DesignLintRuleMode | None:
        """Resolve a mode only from an override or catalog stored in the report."""
        override = self.override_for(rule_id)
        if override is not None:
            return override.mode
        return self._catalog_modes.get(rule_id)


def validate_report_policy_semantics(inputs: ReportPolicySemanticsValidationInput) -> None:
    """Reject policy summaries that contradict the report's findings or each other."""
    for finding in inputs.findings:
        expected_fingerprint = finding_fingerprint(
            rule_id=finding.rule_id,
            subject=finding.subject,
            evidence=finding.evidence,
        )
        if finding.fingerprint != expected_fingerprint:
            raise ValueError("Finding fingerprint must match its rule, subject, and evidence")

    policy = DesignLintReportPolicyIndex(
        rule_catalog=inputs.rule_catalog,
        rule_overrides=inputs.rule_overrides,
        stale_ignores=inputs.stale_ignores,
    )
    stale_finding_overlap = sorted(
        {
            finding.fingerprint
            for finding in inputs.findings
            if policy.stale_ignore_for(finding.fingerprint) is not None
        }
    )
    if stale_finding_overlap:
        raise ValueError(
            f"Design-lint stale ignores overlap reported findings: {stale_finding_overlap}"
        )

    for finding in inputs.findings:
        override = policy.override_for(finding.rule_id)
        expected_mode = policy.expected_mode_for(finding.rule_id)
        if expected_mode is not None and finding.mode != expected_mode:
            raise ValueError(
                f"Finding {finding.rule_id} mode does not match the report catalog and overrides"
            )

        is_rule_off = finding.disposition == "RULE_OFF"
        if (finding.mode == "off") != is_rule_off:
            raise ValueError("Finding off mode and RULE_OFF disposition must agree")
        if finding.disposition == "IGNORED" and finding.reason is None:
            raise ValueError("Ignored findings must retain their policy reason")
        if is_rule_off and override is not None and finding.reason != override.reason:
            raise ValueError("RULE_OFF finding reason must match its rule override")
