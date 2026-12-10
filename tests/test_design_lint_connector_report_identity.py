"""Aggregate reports require interface-catalog identity for catalog-backed coverage."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

_NETLIST_SHA256 = "a" * 64
_CATALOG_SHA256 = "b" * 64
_CATALOG_PATH = "interfaces/usb-c/catalog.json"


def _coverage(
    *,
    status: Literal["COMPLETE", "BLOCKED"] = "COMPLETE",
    project_interfaces: tuple[str, ...] = ("usb-c",),
    interface_catalog_path: str | None = None,
    interface_catalog_sha256: str | None = None,
    issue: str | None = None,
) -> ConnectorCoverageReport:
    return ConnectorCoverageReport(
        status=status,
        scope="Synthetic connector report identity",
        netlist_sha256=_NETLIST_SHA256,
        project_interfaces=project_interfaces,
        inventory_review_basis=("Synthetic reviewed inventory" if status == "COMPLETE" else None),
        interface_catalog_path=interface_catalog_path,
        interface_catalog_sha256=interface_catalog_sha256,
        issue=issue,
    )


def _report(
    coverage: ConnectorCoverageReport,
    *,
    status: Literal["PASS", "BLOCKED"] = "PASS",
) -> DesignLintReport:
    return DesignLintReport(
        status=status,
        project_id="controller",
        netlist_sha256=_NETLIST_SHA256,
        connector_coverage=coverage,
    )


def test_complete_catalog_backed_coverage_requires_catalog_identity() -> None:
    coverage = _coverage()

    with pytest.raises(ValueError, match="retain its source path and digest"):
        _report(coverage)


@pytest.mark.parametrize(
    ("interface_catalog_path", "interface_catalog_sha256"),
    ((_CATALOG_PATH, None), (None, _CATALOG_SHA256)),
)
def test_catalog_backed_coverage_rejects_partial_catalog_identity(
    interface_catalog_path: str | None,
    interface_catalog_sha256: str | None,
) -> None:
    coverage = _coverage(
        interface_catalog_path=interface_catalog_path,
        interface_catalog_sha256=interface_catalog_sha256,
    )

    with pytest.raises(ValueError, match="retain its source path and digest"):
        _report(coverage)


def test_complete_connector_coverage_accepts_matching_catalog_identity() -> None:
    coverage = _coverage(
        interface_catalog_path=_CATALOG_PATH,
        interface_catalog_sha256=_CATALOG_SHA256,
    )

    report = _report(coverage)

    assert report.connector_coverage is not None
    assert report.connector_coverage.uses_interface_catalog


def test_complete_coverage_without_catalog_remains_valid_when_no_catalog_is_used() -> None:
    coverage = _coverage(project_interfaces=())

    report = _report(coverage)

    assert report.connector_coverage is not None
    assert not report.connector_coverage.uses_interface_catalog


def test_blocked_partial_catalog_identity_remains_available_for_diagnosis() -> None:
    coverage = _coverage(
        status="BLOCKED",
        interface_catalog_path=_CATALOG_PATH,
        issue="The configured catalog could not be read",
    )

    report = _report(coverage, status="BLOCKED")

    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "BLOCKED"
    assert report.connector_coverage.interface_catalog_path == _CATALOG_PATH
    assert report.connector_coverage.interface_catalog_sha256 is None
