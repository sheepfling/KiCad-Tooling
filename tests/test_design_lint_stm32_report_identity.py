"""Aggregate design-lint reports bind STM32 evidence to their current sources."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.source_state_models import PathDigestInventory
from kicad_tooling.hwrepo.stm32_pin_map_models import (
    Stm32PinMapCoverageReport,
    Stm32PinMapMismatch,
    Stm32UnmappedDevice,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.interface_lint]

_IOC_PATH = "firmware/controller.ioc"
_OTHER_PATH = "projects/controller/kicad/controller.kicad_sch"
_IOC_SHA256 = "a" * 64
_MAP_SHA256 = "b" * 64
_NETLIST_SHA256 = "c" * 64
_OTHER_SHA256 = "d" * 64
_STALE_SHA256 = "e" * 64


def _coverage(
    *,
    status: Literal["COMPLETE", "INCOMPLETE"] = "COMPLETE",
    ioc_source_hashes: PathDigestInventory | None = None,
    netlist_sha256: str = _NETLIST_SHA256,
    map_sha256: str | None = _MAP_SHA256,
    mismatches: tuple[Stm32PinMapMismatch, ...] = (),
) -> Stm32PinMapCoverageReport:
    return Stm32PinMapCoverageReport(
        status=status,
        map_sha256=map_sha256,
        netlist_sha256=netlist_sha256,
        ioc_source_hashes=ioc_source_hashes or {},
        mapped_pin_count=1 if status == "COMPLETE" else 0,
        mismatches=mismatches,
    )


def _report(
    coverage: Stm32PinMapCoverageReport,
    *,
    source_hashes: PathDigestInventory,
    netlist_sha256: str | None = _NETLIST_SHA256,
) -> DesignLintReport:
    return DesignLintReport(
        status="PASS",
        project_id="controller",
        source_hashes=source_hashes,
        netlist_sha256=netlist_sha256,
        stm32_pin_map_coverage=coverage,
    )


def test_scanned_stm32_coverage_rejects_ioc_digest_conflicting_with_report() -> None:
    coverage = _coverage(ioc_source_hashes={_IOC_PATH: _IOC_SHA256})

    with pytest.raises(ValueError, match="source inventory"):
        _report(coverage, source_hashes={_IOC_PATH: _STALE_SHA256})


def test_scanned_stm32_coverage_rejects_ioc_path_missing_from_report() -> None:
    coverage = _coverage(ioc_source_hashes={_IOC_PATH: _IOC_SHA256})

    with pytest.raises(ValueError, match="source inventory"):
        _report(coverage, source_hashes={})


def test_scanned_stm32_coverage_rejects_another_report_netlist() -> None:
    coverage = _coverage(
        ioc_source_hashes={_IOC_PATH: _IOC_SHA256},
        netlist_sha256=_STALE_SHA256,
    )

    with pytest.raises(ValueError, match="native netlist"):
        _report(coverage, source_hashes={_IOC_PATH: _IOC_SHA256})


def test_scanned_stm32_coverage_requires_ioc_identity_for_authored_map() -> None:
    coverage = _coverage(ioc_source_hashes={})

    with pytest.raises(ValueError, match="retain its IOC source hashes"):
        _report(coverage, source_hashes={})


def test_scanned_stm32_coverage_rejects_mismatch_row_with_stale_ioc_identity() -> None:
    mismatch = Stm32PinMapMismatch(
        map_id="main-mcu",
        reference="U1",
        port_pin="PA0",
        symbol_pin="1",
        expected_net="BUTTON",
        observed_nets=("BUTTON",),
        accepted_ioc_signals=("ADC1_IN0",),
        observed_ioc_signal="ADC1_IN0",
        accepted_ioc_gpio_labels=None,
        observed_ioc_gpio_label=None,
        ioc_path=_IOC_PATH,
        ioc_sha256=_STALE_SHA256,
        map_sha256=_MAP_SHA256,
        netlist_sha256=_NETLIST_SHA256,
        issues=("Synthetic mismatch identity",),
    )
    coverage = _coverage(ioc_source_hashes={_IOC_PATH: _IOC_SHA256}, mismatches=(mismatch,))

    with pytest.raises(ValueError, match="mismatch evidence.*source identity"):
        _report(coverage, source_hashes={_IOC_PATH: _IOC_SHA256})


def test_unmapped_stm32_row_must_use_the_coverage_netlist() -> None:
    coverage = Stm32PinMapCoverageReport(
        status="INCOMPLETE",
        netlist_sha256=_NETLIST_SHA256,
        unmapped_devices=(
            Stm32UnmappedDevice(
                reference="U2",
                observed_part="STM32F103C8T6",
                netlist_sha256=_STALE_SHA256,
            ),
        ),
    )

    with pytest.raises(ValueError, match="unmapped-device evidence.*netlist identity"):
        _report(coverage, source_hashes={})


def test_matching_stm32_ioc_identity_allows_unrelated_report_sources() -> None:
    coverage = _coverage(ioc_source_hashes={_IOC_PATH: _IOC_SHA256})
    sources = {_IOC_PATH: _IOC_SHA256, _OTHER_PATH: _OTHER_SHA256}

    report = _report(coverage, source_hashes=sources)

    assert report.source_hashes == sources
    assert report.stm32_pin_map_coverage.ioc_source_hashes == {_IOC_PATH: _IOC_SHA256}


def test_unmapped_incomplete_coverage_without_authored_map_needs_no_ioc_hash() -> None:
    coverage = Stm32PinMapCoverageReport(
        status="INCOMPLETE",
        netlist_sha256=_NETLIST_SHA256,
        unmapped_devices=(
            Stm32UnmappedDevice(
                reference="U2",
                observed_part="STM32F103C8T6",
                netlist_sha256=_NETLIST_SHA256,
            ),
        ),
    )

    report = _report(coverage, source_hashes={})

    assert report.stm32_pin_map_coverage.status == "INCOMPLETE"


def test_blocked_stm32_coverage_keeps_stale_identity_as_diagnosis() -> None:
    coverage = Stm32PinMapCoverageReport(
        status="BLOCKED",
        mode="review",
        map_sha256=_MAP_SHA256,
        netlist_sha256=_STALE_SHA256,
        ioc_source_hashes={_IOC_PATH: _STALE_SHA256},
        issue="Current source identity was unavailable",
    )

    report = _report(coverage, source_hashes={_IOC_PATH: _IOC_SHA256})

    assert report.stm32_pin_map_coverage.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.ioc_source_hashes[_IOC_PATH] == _STALE_SHA256
