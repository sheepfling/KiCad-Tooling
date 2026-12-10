"""STM32 coverage must stay bound to the active netlist and authored map."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate, evaluate_request
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_stm32_candidates import stm32_candidates
from kicad_tooling.hwrepo.design_lint_stm32_coverage import (
    resolve_stm32_pin_map_coverage,
    scan_stm32_pin_maps,
)
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory
from kicad_tooling.hwrepo.stm32_pin_map_models import (
    Stm32CubeMxPinMap,
    Stm32PinMapCoverageReport,
    Stm32PinRequirement,
    Stm32UnmappedDevice,
)
from tests.design_lint_candidate_inputs_support import candidate_inputs
from tests.design_lint_evaluation_support import empty_design_lint_evaluation_request

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.interface_lint]

_IOC_FIXTURE = Path(__file__).parent / "fixtures/design_lint/stm32-pin-map/valid.ioc"
_CURRENT_NETLIST = "a" * 64
_OLD_NETLIST = "b" * 64


def _evaluate(
    project_id: str,
    report_coach: ContractCoachReport,
    policy: DesignLintPolicy,
    *,
    stm32_pin_map_coverage: Stm32PinMapCoverageReport | None = None,
    current_stm32_ioc_source_hashes: SourceHashInventory | None = None,
) -> DesignLintReport:
    request = replace(
        empty_design_lint_evaluation_request(project_id, report_coach, policy),
        stm32_pin_map_coverage=stm32_pin_map_coverage,
    )
    if current_stm32_ioc_source_hashes is not None:
        request = replace(
            request,
            current_stm32_ioc_source_hashes=current_stm32_ioc_source_hashes,
        )
    return evaluate_request(request)


def _pin_map(*, basis: str = "Reviewed synthetic pin map") -> Stm32CubeMxPinMap:
    return Stm32CubeMxPinMap(
        id="main-mcu",
        basis=basis,
        reference="U1",
        expected_symbol="Synthetic:STM32F103",
        expected_part="STM32F103C8T6",
        ioc_path="firmware/controller.ioc",
        package_pins=("PA0",),
        pins=(
            Stm32PinRequirement(
                port_pin="PA0",
                symbol_pin="1",
                expected_net="BUTTON",
                accepted_ioc_signals=("GPIO_Output",),
                accepted_ioc_gpio_labels=("BUTTON",),
            ),
        ),
    )


def _netlist() -> NetlistContract:
    return NetlistContract(
        components={
            "U1": ComponentContract(
                value="STM32F103C8T6",
                footprint="Synthetic:LQFP-48",
            )
        },
        nets={"BUTTON": ("U1.1",)},
        component_symbols={"U1": "Synthetic:STM32F103"},
        component_pin_numbers={"U1": ("1",)},
    )


def _coach(netlist_sha256: str = _CURRENT_NETLIST) -> ContractCoachReport:
    return ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-stm32-freshness",
        observed=_netlist(),
        netlist_sha256=netlist_sha256,
    )


def _scanned_coverage(tmp_path: Path, policy: DesignLintPolicy) -> Stm32PinMapCoverageReport:
    source = tmp_path / "firmware/controller.ioc"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(_IOC_FIXTURE.read_bytes())
    return scan_stm32_pin_maps(tmp_path, policy, _netlist(), _CURRENT_NETLIST)


def test_old_netlist_coverage_is_blocked_without_stale_candidates_or_source_hashes(
    tmp_path: Path,
) -> None:
    policy = DesignLintPolicy(stm32_pin_maps=(_pin_map(),))
    coverage = _scanned_coverage(tmp_path, policy)
    assert coverage.status == "COMPLETE"
    assert coverage.mismatches

    report = _evaluate(
        "synthetic-stm32-freshness",
        _coach(_OLD_NETLIST),
        policy,
        stm32_pin_map_coverage=coverage,
    )

    assert report.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.mismatches == ()
    assert "different or unavailable native netlist hash" in (
        report.stm32_pin_map_coverage.issue or ""
    )
    assert "firmware/controller.ioc" not in report.source_hashes
    assert not any(item.rule_id == "mcu.stm32_cubemx_pin_map" for item in report.findings)


def test_map_change_blocks_previous_coverage(tmp_path: Path) -> None:
    old_policy = DesignLintPolicy(stm32_pin_maps=(_pin_map(),))
    coverage = _scanned_coverage(tmp_path, old_policy)
    new_map = _pin_map(basis="Updated reviewed pin map")
    new_policy = old_policy.model_copy(update={"stm32_pin_maps": (new_map,)})

    report = _evaluate(
        "synthetic-stm32-freshness",
        _coach(),
        new_policy,
        stm32_pin_map_coverage=coverage,
    )

    assert report.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.status == "BLOCKED"
    assert "different or unavailable authored map digest" in (
        report.stm32_pin_map_coverage.issue or ""
    )
    assert not any(item.rule_id == "mcu.stm32_cubemx_pin_map" for item in report.findings)


def test_configured_map_cannot_be_satisfied_by_not_requested_record() -> None:
    policy = DesignLintPolicy(stm32_pin_maps=(_pin_map(),))

    report = _evaluate(
        "synthetic-stm32-freshness",
        _coach(),
        policy,
        stm32_pin_map_coverage=Stm32PinMapCoverageReport(),
    )

    assert report.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.netlist_sha256 == _CURRENT_NETLIST
    assert "no source-bound comparison coverage" in (report.stm32_pin_map_coverage.issue or "")


def test_ioc_coverage_cannot_supply_its_own_current_source_identity(
    tmp_path: Path,
) -> None:
    policy = DesignLintPolicy(stm32_pin_maps=(_pin_map(),))
    coverage = _scanned_coverage(tmp_path, policy)

    report = _evaluate(
        "synthetic-stm32-freshness",
        _coach(),
        policy,
        stm32_pin_map_coverage=coverage,
    )

    assert report.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.mismatches == ()
    assert "current stm32 source identity" in (report.stm32_pin_map_coverage.issue or "").casefold()
    assert "firmware/controller.ioc" not in report.source_hashes


def test_legacy_evaluator_cannot_supply_current_ioc_source_identity(
    tmp_path: Path,
) -> None:
    policy = DesignLintPolicy(stm32_pin_maps=(_pin_map(),))
    coverage = _scanned_coverage(tmp_path, policy)

    report = evaluate(
        "synthetic-stm32-freshness",
        _coach(),
        policy,
        stm32_pin_map_coverage=coverage,
    )

    assert report.status == "BLOCKED"
    assert report.stm32_pin_map_coverage.status == "BLOCKED"
    assert "current stm32 source identity" in (report.stm32_pin_map_coverage.issue or "").casefold()
    assert "firmware/controller.ioc" not in report.source_hashes


def test_matching_current_ioc_source_identity_keeps_scanned_coverage(
    tmp_path: Path,
) -> None:
    policy = DesignLintPolicy(stm32_pin_maps=(_pin_map(),))
    coverage = _scanned_coverage(tmp_path, policy)
    report = _evaluate(
        "synthetic-stm32-freshness",
        _coach(),
        policy,
        stm32_pin_map_coverage=coverage,
        current_stm32_ioc_source_hashes=coverage.ioc_source_hashes,
    )

    assert report.stm32_pin_map_coverage.status == "COMPLETE"
    assert (
        report.source_hashes["firmware/controller.ioc"]
        == coverage.ioc_source_hashes["firmware/controller.ioc"]
    )
    assert any(item.rule_id == "mcu.stm32_cubemx_pin_map" for item in report.findings)


def test_off_policy_discards_previously_scanned_candidates(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        stm32_pin_maps=(_pin_map(),),
        rules=(
            DesignLintRuleOverride(
                rule_id="mcu.stm32_cubemx_pin_map",
                mode="off",
                reason="Synthetic disabled-mode control",
            ),
        ),
    )
    coverage = _scanned_coverage(tmp_path, DesignLintPolicy(stm32_pin_maps=(_pin_map(),)))

    report = _evaluate(
        "synthetic-stm32-freshness",
        _coach(_OLD_NETLIST),
        policy,
        stm32_pin_map_coverage=coverage,
    )

    assert report.stm32_pin_map_coverage.status == "DISABLED"
    assert report.stm32_pin_map_coverage.mismatches == ()
    assert not any(item.rule_id == "mcu.stm32_cubemx_pin_map" for item in report.findings)


def test_conflicting_ioc_source_hash_blocks_coverage_instead_of_raising(
    tmp_path: Path,
) -> None:
    policy = DesignLintPolicy(stm32_pin_maps=(_pin_map(),))
    coverage = _scanned_coverage(tmp_path, policy)
    resolution = resolve_stm32_pin_map_coverage(
        _coach(),
        policy,
        coverage,
        current_ioc_source_hashes={"firmware/controller.ioc": "c" * 64},
    )

    assert resolution.coverage.status == "BLOCKED"
    assert resolution.coverage.mismatches == ()
    assert "current stm32 source identity" in (resolution.coverage.issue or "").casefold()
    assert "firmware/controller.ioc" not in resolution.source_hashes
    with pytest.raises(TypeError):
        resolution.source_hashes["firmware/unexpected.ioc"] = "d" * 64


def test_typed_candidate_bundle_rejects_stale_stm32_coverage() -> None:
    observed = _netlist()
    inputs = candidate_inputs(observed, netlist_sha256=_CURRENT_NETLIST)
    stale_coverage = Stm32PinMapCoverageReport(
        status="INCOMPLETE",
        netlist_sha256=_OLD_NETLIST,
        unmapped_devices=(
            Stm32UnmappedDevice(
                reference="U1",
                observed_part="STM32F103C8T6",
                netlist_sha256=_OLD_NETLIST,
            ),
        ),
    )

    with pytest.raises(ValueError, match="STM32 pin-map coverage must match"):
        replace(inputs, stm32_pin_map_coverage=stale_coverage)


def test_blocked_coverage_never_becomes_a_finding(tmp_path: Path) -> None:
    policy = DesignLintPolicy(stm32_pin_maps=(_pin_map(),))
    coverage = _scanned_coverage(tmp_path, policy).model_copy(
        update={"status": "BLOCKED", "issue": "Synthetic stale-coverage control"}
    )

    assert stm32_candidates(coverage) == ()
