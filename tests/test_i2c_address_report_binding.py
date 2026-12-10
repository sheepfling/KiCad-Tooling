"""Bind published I2C mismatch and collision findings to coverage rows."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures.i2c_addresses import (
    address_map,
    address_netlist,
    coach,
    responder,
    unmapped_responder_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def _mismatch_report() -> DesignLintReport:
    specification = address_map(responder("U1", address=0x50))
    observed = address_netlist(specification, strap_values={"U1": 1})
    return evaluate(
        "synthetic-i2c-addresses",
        coach(observed),
        DesignLintPolicy(i2c_address_map=specification),
    )


def _collision_report() -> DesignLintReport:
    specification = address_map(
        responder("U1", strap=False),
        responder("U2", strap=False),
    )
    observed = address_netlist(specification)
    return evaluate(
        "synthetic-i2c-addresses",
        coach(observed),
        DesignLintPolicy(i2c_address_map=specification),
    )


def _unmapped_report() -> DesignLintReport:
    return evaluate(
        "synthetic-i2c-addresses",
        coach(unmapped_responder_netlist()),
        DesignLintPolicy(),
    )


def _revalidate(
    report: DesignLintReport,
    findings: tuple[DesignLintFinding, ...],
) -> DesignLintReport:
    payload = report.model_dump(mode="python")
    payload["findings"] = findings
    return DesignLintReport.model_validate(payload)


@pytest.mark.parametrize("report_factory", (_mismatch_report, _collision_report, _unmapped_report))
def test_report_accepts_the_complete_source_projection(
    report_factory: Callable[[], DesignLintReport],
) -> None:
    report = report_factory()

    reparsed = _revalidate(report, report.findings)

    assert reparsed.findings == report.findings


@pytest.mark.parametrize("field", ("fingerprint", "subject", "message", "evidence"))
def test_report_rejects_an_altered_source_projection(field: str) -> None:
    report = _mismatch_report()
    finding = next(item for item in report.findings if item.rule_id == "bus.i2c_address_mismatch")
    updates = {
        "fingerprint": "0" * 64,
        "subject": "U1 on an unrelated segment",
        "message": "Altered I2C address message.",
        "evidence": {"segment": ("OTHER",)},
    }
    changed = finding.model_copy(update={field: updates[field]})
    findings = tuple(changed if item is finding else item for item in report.findings)

    with pytest.raises(ValueError, match="I2C address findings must match"):
        _revalidate(report, findings)


@pytest.mark.parametrize("kind", ("missing", "duplicate"))
def test_report_rejects_missing_or_duplicate_address_findings(kind: str) -> None:
    report = _collision_report()
    collision = next(
        item for item in report.findings if item.rule_id == "bus.i2c_address_collision"
    )
    findings = (
        tuple(item for item in report.findings if item is not collision)
        if kind == "missing"
        else (*report.findings, collision)
    )

    with pytest.raises(ValueError, match="I2C address findings must match"):
        _revalidate(report, findings)


def test_report_rejects_an_unknown_address_finding() -> None:
    report = _collision_report()
    collision = next(
        item for item in report.findings if item.rule_id == "bus.i2c_address_collision"
    )
    subject = "UNKNOWN: U9, U10 at 0x50"
    candidate = Candidate(
        rule_id=collision.rule_id,
        subject=subject,
        message=collision.message,
        evidence=collision.evidence,
    )
    unknown = collision.model_copy(
        update={"subject": subject, "fingerprint": candidate_fingerprint(candidate)}
    )
    findings = tuple(unknown if item is collision else item for item in report.findings)

    with pytest.raises(ValueError, match="I2C address findings must match"):
        _revalidate(report, findings)


def test_report_rejects_an_unknown_unmapped_responder_finding() -> None:
    report = _unmapped_report()
    finding = next(item for item in report.findings if item.rule_id == "bus.i2c_unmapped_responder")
    subject = "U9: I2C address-map coverage"
    candidate = Candidate(
        rule_id=finding.rule_id,
        subject=subject,
        message=finding.message,
        evidence=finding.evidence,
    )
    unknown = finding.model_copy(
        update={"subject": subject, "fingerprint": candidate_fingerprint(candidate)}
    )
    findings = tuple(unknown if item is finding else item for item in report.findings)

    with pytest.raises(ValueError, match="I2C address findings must match"):
        _revalidate(report, findings)


@pytest.mark.parametrize("field", ("fingerprint", "subject", "message", "evidence"))
def test_report_rejects_an_altered_unmapped_responder_projection(field: str) -> None:
    report = _unmapped_report()
    finding = next(item for item in report.findings if item.rule_id == "bus.i2c_unmapped_responder")
    updates = {
        "fingerprint": "0" * 64,
        "subject": "U9: I2C address-map coverage",
        "message": "Altered unmapped responder message.",
        "evidence": {"responder": ("U9",)},
    }
    changed = finding.model_copy(update={field: updates[field]})
    findings = tuple(changed if item is finding else item for item in report.findings)

    with pytest.raises(ValueError, match="I2C address findings must match"):
        _revalidate(report, findings)


@pytest.mark.parametrize("kind", ("missing", "duplicate"))
def test_report_rejects_missing_or_duplicate_unmapped_responder_findings(kind: str) -> None:
    report = _unmapped_report()
    unmapped = next(
        item for item in report.findings if item.rule_id == "bus.i2c_unmapped_responder"
    )
    findings = (
        tuple(item for item in report.findings if item is not unmapped)
        if kind == "missing"
        else (*report.findings, unmapped)
    )

    with pytest.raises(ValueError, match="I2C address findings must match"):
        _revalidate(report, findings)


def test_current_report_requires_a_persisted_unmapped_responder_scan() -> None:
    report = _unmapped_report()
    payload = report.model_dump(mode="python")
    coverage = payload["i2c_address_coverage"]
    assert isinstance(coverage, dict)
    coverage["unmapped_responder_coverage"] = {
        "status": "NOT_REQUESTED",
        "address_map_sha256": None,
        "netlist_sha256": None,
        "responders": (),
        "issue": None,
    }

    with pytest.raises(ValueError, match="complete source-bound inventory"):
        DesignLintReport.model_validate(payload)


def test_schema_v15_remains_compatible_with_legacy_unmapped_findings() -> None:
    report = _unmapped_report()
    payload = report.model_dump(mode="python")
    payload["schema_version"] = "15"
    coverage = payload["i2c_address_coverage"]
    assert isinstance(coverage, dict)
    coverage.pop("unmapped_responder_coverage")

    restored = DesignLintReport.model_validate(payload)

    assert restored.schema_version == "15"
    assert any(item.rule_id == "bus.i2c_unmapped_responder" for item in restored.findings)
