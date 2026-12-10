"""Source-bound coverage and stale-map regressions for external protection."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.design_lint import evaluate as evaluate_design_lint
from kicad_tooling.hwrepo.electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
)
from kicad_tooling.hwrepo.external_protection import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.external_protection_support import (
    connector_coverage,
    observed_netlist,
    protection_map,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
]


@pytest.mark.evidence_lint
def test_stale_external_protection_coverage_blocks_before_its_rows_become_findings() -> None:
    observed = observed_netlist()
    stale = evaluate(None, observed, connector_coverage(), "b" * 64).model_copy(
        update={"scope": "synthetic reviewed connector scope"}
    )
    assert stale.status == "UNDECLARED"
    assert stale.entries

    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256="a" * 64,
        observed=observed,
    )
    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(),
        external_protection_coverage=stale,
    )

    assert report.status == "BLOCKED"
    assert report.external_protection_coverage.status == "BLOCKED"
    assert report.external_protection_coverage.netlist_sha256 == "b" * 64
    assert report.external_protection_coverage.scope == stale.scope
    assert report.external_protection_coverage.entries == ()
    assert any("different or unavailable native netlist hash" in issue for issue in report.issues)
    assert not any(finding.rule_id.startswith("protection.") for finding in report.findings)


@pytest.mark.parametrize(
    ("current_path", "current_digest"),
    (
        ("contracts/electrical.json", "b" * 64),
        ("contracts/renamed-electrical.json", "a" * 64),
        (None, None),
    ),
)
@pytest.mark.evidence_lint
def test_stale_contract_identity_blocks_existing_contract_protection_rows(
    current_path: str | None,
    current_digest: str | None,
) -> None:
    observed = observed_netlist()
    netlist_digest = "e" * 64
    coverage = evaluate(
        None,
        observed,
        connector_coverage(),
        netlist_digest,
        handled_by_existing_contract={"J1.1": "USB_DP"},
        electrical_contract_path="contracts/electrical.json",
        electrical_contract_sha256="a" * 64,
    )
    assert coverage.status == "COMPLETE"
    assert coverage.entries[0].status == "HANDLED_BY_EXISTING_CONTRACT"

    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=netlist_digest,
        observed=observed,
    )
    current_source = (
        None
        if current_path is None or current_digest is None
        else ElectricalContractSourceIdentity(path=current_path, sha256=current_digest)
    )

    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(),
        external_protection_coverage=coverage,
        electrical_contract_source_identity=current_source,
    )

    assert report.status == "BLOCKED"
    assert report.external_protection_coverage.status == "BLOCKED"
    assert report.external_protection_coverage.entries == ()
    assert report.external_protection_coverage.electrical_contract_path == (
        "contracts/electrical.json"
    )
    assert report.external_protection_coverage.electrical_contract_sha256 == "a" * 64
    assert any(
        "different or unavailable electrical-contract source" in issue for issue in report.issues
    )
    assert not any(finding.rule_id.startswith("protection.") for finding in report.findings)


@pytest.mark.evidence_lint
def test_matching_contract_identity_preserves_existing_contract_protection_rows() -> None:
    observed = observed_netlist()
    netlist_digest = "e" * 64
    contract_identity = ElectricalContractSourceIdentity(
        path="contracts/electrical.json",
        sha256="a" * 64,
    )
    coverage = evaluate(
        None,
        observed,
        connector_coverage(),
        netlist_digest,
        handled_by_existing_contract={"J1.1": "USB_DP"},
        electrical_contract_path=contract_identity.path,
        electrical_contract_sha256=contract_identity.sha256,
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=netlist_digest,
        observed=observed,
    )

    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(),
        external_protection_coverage=coverage,
        electrical_contract_source_identity=contract_identity,
    )

    assert report.external_protection_coverage.status == "COMPLETE"
    assert report.external_protection_coverage.entries[0].status == ("HANDLED_BY_EXISTING_CONTRACT")


@pytest.mark.evidence_lint
def test_contract_independent_protection_coverage_does_not_require_contract_identity() -> None:
    observed = observed_netlist()
    netlist_digest = "e" * 64
    coverage = evaluate(protection_map(), observed, connector_coverage(), netlist_digest)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=netlist_digest,
        observed=observed,
    )

    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(external_protection_map=protection_map()),
        external_protection_coverage=coverage,
        electrical_contract_source_identity=ElectricalContractSourceIdentity(
            path="contracts/electrical.json",
            sha256="a" * 64,
        ),
    )

    assert report.external_protection_coverage.status == "COMPLETE"


@pytest.mark.evidence_lint
def test_external_protection_coverage_blocks_when_its_authored_map_was_removed() -> None:
    observed = observed_netlist()
    digest = "f" * 64
    stale = evaluate(protection_map(), observed, connector_coverage(), digest)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=digest,
        observed=observed,
    )

    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(),
        external_protection_coverage=stale,
    )

    assert report.status == "BLOCKED"
    assert report.external_protection_coverage.status == "BLOCKED"
    assert report.external_protection_coverage.authored_map_configured is True
    assert report.external_protection_coverage.map_sha256 == stale.map_sha256
    assert report.external_protection_coverage.entries == ()
    assert any("no longer configured" in issue for issue in report.issues)
    assert not any(finding.rule_id.startswith("protection.") for finding in report.findings)


@pytest.mark.evidence_lint
def test_external_protection_coverage_blocks_when_its_authored_map_changed() -> None:
    observed = observed_netlist()
    digest = "f" * 64
    stale = evaluate(protection_map(), observed, connector_coverage(), digest)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=digest,
        observed=observed,
    )

    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(external_protection_map=protection_map(disposition="not_required")),
        external_protection_coverage=stale,
    )

    assert report.status == "BLOCKED"
    assert report.external_protection_coverage.status == "BLOCKED"
    assert report.external_protection_coverage.map_sha256 == stale.map_sha256
    assert report.external_protection_coverage.entries == ()
    assert any("current authored map hash" in issue for issue in report.issues)
    assert not any(finding.rule_id.startswith("protection.") for finding in report.findings)


@pytest.mark.evidence_lint
def test_legacy_external_protection_coverage_without_map_state_is_blocked() -> None:
    observed = observed_netlist()
    digest = "f" * 64
    legacy_coverage = evaluate(protection_map(), observed, connector_coverage(), digest).model_copy(
        update={"authored_map_configured": None, "map_sha256": None}
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=digest,
        observed=observed,
    )

    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(),
        external_protection_coverage=legacy_coverage,
    )

    assert report.status == "BLOCKED"
    assert report.external_protection_coverage.status == "BLOCKED"
    assert report.external_protection_coverage.authored_map_configured is None
    assert report.external_protection_coverage.entries == ()
    assert any(
        "does not record its authored-map configuration state" in issue for issue in report.issues
    )
    assert not any(finding.rule_id.startswith("protection.") for finding in report.findings)


@pytest.mark.evidence_lint
def test_unavailable_netlist_keeps_the_external_protection_evidence_gap_visible() -> None:
    stale = evaluate(None, observed_netlist(), connector_coverage(), "b" * 64)
    coach = ContractCoachReport(
        status="BLOCKED",
        project_id="synthetic",
        issues=("Native netlist evidence is unavailable",),
    )

    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(),
        external_protection_coverage=stale,
    )

    assert report.status == "BLOCKED"
    assert report.external_protection_coverage.status == "BLOCKED"
    assert report.external_protection_coverage.netlist_sha256 == "b" * 64
    assert any("different or unavailable native netlist hash" in issue for issue in report.issues)


@pytest.mark.evidence_lint
def test_missing_coach_report_retains_current_external_protection_coverage() -> None:
    digest = "f" * 64
    coverage = evaluate(None, observed_netlist(), connector_coverage(), digest)
    coach = ContractCoachReport(
        status="BLOCKED",
        project_id="synthetic",
        netlist_sha256=digest,
        issues=("A separate native-evidence check is unavailable",),
    )

    report = evaluate_design_lint(
        "synthetic",
        coach,
        DesignLintPolicy(),
        external_protection_coverage=coverage,
    )

    assert report.status == "BLOCKED"
    assert report.external_protection_coverage.status == "UNDECLARED"
    assert report.external_protection_coverage.entries == coverage.entries
    assert not any(finding.rule_id.startswith("protection.") for finding in report.findings)


@pytest.mark.evidence_lint
def test_blocked_external_protection_coverage_cannot_emit_candidates_from_retained_rows() -> None:
    observed = observed_netlist()
    coverage = evaluate(None, observed, connector_coverage(), "b" * 64).model_copy(
        update={"status": "BLOCKED", "issue": "stale source"}
    )

    assert not any(
        finding.rule_id.startswith("protection.")
        for finding in candidates(observed, external_protection_coverage=coverage)
    )
