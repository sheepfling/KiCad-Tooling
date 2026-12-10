"""STM32 pin-map coverage, policy, and source-evidence regressions."""

from __future__ import annotations

import hashlib
import tempfile
from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import fingerprint
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_stm32_candidate_evidence import (
    Stm32PinMapCandidate,
    Stm32PinMapMismatchFindingEvidence,
    Stm32UnmappedDeviceFindingEvidence,
)
from kicad_tooling.hwrepo.design_lint_stm32_candidates import stm32_candidates
from kicad_tooling.hwrepo.design_lint_stm32_coverage import scan_stm32_pin_maps
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory
from kicad_tooling.hwrepo.stm32_pin_map_models import Stm32PinMapCoverageReport
from tests.design_lint_evaluation_support import empty_design_lint_evaluation_request
from tests.stm32_pin_map_support import (
    IOC_FIXTURE,
    NETLIST_SHA256,
    coach,
    sample_map,
    sample_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.interface_lint]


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


def test_ioc_source_is_hash_bound_and_rule_policy_is_configurable() -> None:
    with tempfile.TemporaryDirectory(prefix="stm32-ioc-policy-") as temporary:
        root = Path(temporary)
        source = root / "firmware/controller.ioc"
        source.parent.mkdir()
        source.write_bytes(IOC_FIXTURE.read_bytes())
        pin_map = sample_map("firmware/controller.ioc")
        policy = DesignLintPolicy(stm32_pin_maps=(pin_map,))
        observed = sample_netlist()
        coverage = scan_stm32_pin_maps(root, policy, observed, NETLIST_SHA256)
        report = _evaluate(
            "synthetic-stm32-map",
            coach(observed),
            policy,
            stm32_pin_map_coverage=coverage,
            current_stm32_ioc_source_hashes=coverage.ioc_source_hashes,
        )
        assert report.status == "PASS"
        source_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
        assert report.source_hashes["firmware/controller.ioc"] == source_sha256
        assert coverage.ioc_source_hashes["firmware/controller.ioc"] == source_sha256
        source.write_bytes(source.read_bytes().replace(b"I2C1_SCL", b"I2C1_SDA", 1))
        faulty_coverage = scan_stm32_pin_maps(root, policy, observed, NETLIST_SHA256)
        review = _evaluate(
            "synthetic-stm32-map",
            coach(observed),
            policy,
            stm32_pin_map_coverage=faulty_coverage,
            current_stm32_ioc_source_hashes=faulty_coverage.ioc_source_hashes,
        )
        finding = next(
            item for item in review.findings if item.rule_id == "mcu.stm32_cubemx_pin_map"
        )
        assert review.status == "REVIEW"
        assert faulty_coverage.status == "COMPLETE"
        blocked = _evaluate(
            "synthetic-stm32-map",
            coach(observed),
            policy.model_copy(
                update={
                    "rules": (
                        DesignLintRuleOverride(
                            rule_id="mcu.stm32_cubemx_pin_map",
                            mode="block",
                            reason="The reviewed firmware pin map is a release requirement",
                        ),
                    )
                }
            ),
            stm32_pin_map_coverage=faulty_coverage,
            current_stm32_ioc_source_hashes=faulty_coverage.ioc_source_hashes,
        )
        assert blocked.status == "FAIL"
        ignored = _evaluate(
            "synthetic-stm32-map",
            coach(observed),
            policy.model_copy(
                update={
                    "ignores": (
                        DesignLintIgnore(
                            rule_id=finding.rule_id,
                            fingerprint=finding.fingerprint,
                            reason="Reviewed synthetic alternate firmware configuration",
                        ),
                    )
                }
            ),
            stm32_pin_map_coverage=faulty_coverage,
            current_stm32_ioc_source_hashes=faulty_coverage.ioc_source_hashes,
        )
        assert ignored.status == "PASS"
        ignored_finding = next(item for item in ignored.findings if item.rule_id == finding.rule_id)
        assert ignored_finding.disposition == "IGNORED"
        source.write_text(
            source.read_text(encoding="utf-8").replace(
                "PB6.Signal=I2C1_SDA", "PB6.Signal=I2C1_SCK", 1
            ),
            encoding="utf-8",
        )
        changed_after_ignore = scan_stm32_pin_maps(root, policy, observed, NETLIST_SHA256)
        stale_ignore_report = _evaluate(
            "synthetic-stm32-map",
            coach(observed),
            policy.model_copy(
                update={
                    "ignores": (
                        DesignLintIgnore(
                            rule_id=finding.rule_id,
                            fingerprint=finding.fingerprint,
                            reason="Reviewed synthetic alternate firmware configuration",
                        ),
                    )
                }
            ),
            stm32_pin_map_coverage=changed_after_ignore,
            current_stm32_ioc_source_hashes=changed_after_ignore.ioc_source_hashes,
        )
        assert stale_ignore_report.status == "REVIEW"
        assert len(stale_ignore_report.stale_ignores) == 1
        assert stale_ignore_report.stale_ignores[0].fingerprint == finding.fingerprint
        assert any(
            item.rule_id == finding.rule_id and item.disposition == "OPEN"
            for item in stale_ignore_report.findings
        )
        disabled_policy = policy.model_copy(
            update={
                "rules": (
                    DesignLintRuleOverride(
                        rule_id="mcu.stm32_cubemx_pin_map",
                        mode="off",
                        reason="This fixture is testing a firmware variant without CubeMX",
                    ),
                )
            }
        )
        disabled_coverage = scan_stm32_pin_maps(root, disabled_policy, observed, NETLIST_SHA256)
        disabled = _evaluate(
            "synthetic-stm32-map",
            coach(observed),
            disabled_policy,
            stm32_pin_map_coverage=disabled_coverage,
        )
        assert disabled.status == "PASS"
        assert disabled.stm32_pin_map_coverage.status == "DISABLED"


def test_unmapped_fitted_stm32_is_reviewed_and_dnp_is_controlled() -> None:
    report = _evaluate("synthetic-stm32-map", coach(sample_netlist()), DesignLintPolicy())
    assert report.status == "REVIEW"
    assert report.stm32_pin_map_coverage.status == "INCOMPLETE"
    assert report.stm32_pin_map_coverage.unmapped_devices[0].reference == "U1"
    dnp_report = _evaluate(
        "synthetic-stm32-map", coach(sample_netlist(dnp=True)), DesignLintPolicy()
    )
    assert dnp_report.status == "PASS"
    assert dnp_report.stm32_pin_map_coverage.status == "NOT_REQUESTED"


@pytest.mark.evidence_lint
def test_stm32_candidates_retain_typed_source_reports_and_projected_evidence() -> None:
    content = IOC_FIXTURE.read_bytes().replace(b"PA0.Signal=GPIO_Input", b"PA0.Signal=GPIO_Output")
    pin_map = sample_map("firmware/controller.ioc")
    policy = DesignLintPolicy(stm32_pin_maps=(pin_map,))
    with tempfile.TemporaryDirectory(prefix="stm32-candidate-evidence-") as temporary:
        root = Path(temporary)
        source = root / pin_map.ioc_path
        source.parent.mkdir(parents=True)
        source.write_bytes(content)
        mapped_report = scan_stm32_pin_maps(root, policy, sample_netlist(), NETLIST_SHA256)

    mapped_candidate = stm32_candidates(mapped_report)[0]
    assert isinstance(mapped_candidate, Stm32PinMapCandidate)
    assert isinstance(mapped_candidate.source_evidence, Stm32PinMapMismatchFindingEvidence)
    assert mapped_candidate.source_evidence.report is mapped_report
    assert mapped_candidate.source_evidence.mismatch is mapped_report.mismatches[0]
    assert mapped_candidate.evidence["accepted_ioc_gpio_label"] == ("BUTTON",)
    assert mapped_candidate.evidence["ioc_sha256"] == (
        mapped_report.ioc_source_hashes["firmware/controller.ioc"],
    )
    legacy_mapped_projection = Candidate(
        rule_id=mapped_candidate.rule_id,
        subject=mapped_candidate.subject,
        message=mapped_candidate.message,
        evidence=mapped_candidate.evidence,
    )
    assert fingerprint(mapped_candidate) == fingerprint(legacy_mapped_projection)
    with pytest.raises(ValueError, match="must match its source projection"):
        replace(mapped_candidate, evidence={"expected_net": ("FORGED",)})

    unmapped_report = _evaluate(
        "synthetic-stm32-map", coach(sample_netlist()), DesignLintPolicy()
    ).stm32_pin_map_coverage
    assert unmapped_report is not None
    unmapped_candidate = stm32_candidates(unmapped_report)[0]
    assert isinstance(unmapped_candidate, Stm32PinMapCandidate)
    assert isinstance(unmapped_candidate.source_evidence, Stm32UnmappedDeviceFindingEvidence)
    assert unmapped_candidate.source_evidence.report is unmapped_report
    assert unmapped_candidate.source_evidence.device is unmapped_report.unmapped_devices[0]
    assert unmapped_candidate.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
    legacy_unmapped_projection = Candidate(
        rule_id=unmapped_candidate.rule_id,
        subject=unmapped_candidate.subject,
        message=unmapped_candidate.message,
        evidence=unmapped_candidate.evidence,
    )
    assert fingerprint(unmapped_candidate) == fingerprint(legacy_unmapped_projection)
