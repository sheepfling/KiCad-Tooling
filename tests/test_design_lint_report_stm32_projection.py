"""Rebuild STM32 report findings from retained CubeMX source observations."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_stm32_candidate_evidence import RULE_ID
from kicad_tooling.hwrepo.design_lint_stm32_coverage import scan_stm32_pin_maps
from tests.design_lint_evaluation_support import empty_design_lint_evaluation_request
from tests.stm32_pin_map_support import (
    IOC_FIXTURE,
    NETLIST_SHA256,
    coach,
    sample_map,
    sample_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.interface_lint,
]


def _mapped_report(tmp_path: Path) -> DesignLintReport:
    """Evaluate one retained IOC mismatch through the normal STM32 route."""
    project_root = tmp_path / "project"
    source = project_root / "firmware/controller.ioc"
    source.parent.mkdir(parents=True)
    source.write_bytes(
        IOC_FIXTURE.read_bytes().replace(b"PA0.Signal=GPIO_Input", b"PA0.Signal=GPIO_Output")
    )
    observed = sample_netlist()
    policy = DesignLintPolicy(stm32_pin_maps=(sample_map("firmware/controller.ioc"),))
    coverage = scan_stm32_pin_maps(project_root, policy, observed, NETLIST_SHA256)
    request = replace(
        empty_design_lint_evaluation_request("synthetic-stm32-map", coach(observed), policy),
        stm32_pin_map_coverage=coverage,
        current_stm32_ioc_source_hashes=coverage.ioc_source_hashes,
    )
    return evaluate_request(request)


def _unmapped_report(_tmp_path: Path) -> DesignLintReport:
    """Evaluate a source-bound, name-discovered STM32 with no authored map."""
    observed = sample_netlist()
    request = empty_design_lint_evaluation_request(
        "synthetic-stm32-map", coach(observed), DesignLintPolicy()
    )
    return evaluate_request(request)


def _tampered_payload(
    report: DesignLintReport,
    field: Literal["subject", "message", "evidence", "fingerprint"],
) -> dict[str, object]:
    payload = report.model_dump(mode="python")
    findings = payload["findings"]
    assert isinstance(findings, tuple)
    finding = next(item for item in findings if item["rule_id"] == RULE_ID)
    if field == "subject":
        finding[field] = f"{finding[field]} (tampered)"
        finding["fingerprint"] = finding_fingerprint(
            rule_id=RULE_ID,
            subject=finding["subject"],
            evidence=finding["evidence"],
        )
    elif field == "message":
        finding[field] = f"{finding[field]} (tampered)"
    elif field == "evidence":
        evidence = finding[field]
        evidence["ioc_sha256"] = ("f" * 64,)
        finding["fingerprint"] = finding_fingerprint(
            rule_id=RULE_ID,
            subject=finding["subject"],
            evidence=evidence,
        )
    else:
        finding[field] = "0" * 64
    return payload


@pytest.mark.parametrize("report_factory", [_mapped_report, _unmapped_report])
def test_schema_39_accepts_the_canonical_stm32_projection(
    tmp_path: Path,
    report_factory: Callable[[Path], DesignLintReport],
) -> None:
    report = report_factory(tmp_path)
    payload = report.model_dump(mode="python")
    payload["schema_version"] = "39"
    payload.pop("protocol_candidate_source_scan", None)

    restored = DesignLintReport.model_validate(payload)

    assert restored.schema_version == "39"
    assert any(item.rule_id == RULE_ID for item in restored.findings)


@pytest.mark.parametrize("field", ["subject", "message", "evidence", "fingerprint"])
def test_schema_39_rejects_stm32_finding_projection_drift(
    tmp_path: Path,
    field: Literal["subject", "message", "evidence", "fingerprint"],
) -> None:
    report = _mapped_report(tmp_path)
    payload = _tampered_payload(report, field)
    payload["schema_version"] = "39"
    payload.pop("protocol_candidate_source_scan", None)

    with pytest.raises(ValueError, match="STM32 findings must match retained coverage sources"):
        DesignLintReport.model_validate(payload)


def test_schema_38_preserves_legacy_stm32_projection_compatibility(tmp_path: Path) -> None:
    report = _mapped_report(tmp_path)
    payload = _tampered_payload(report, "subject")
    payload["schema_version"] = "38"
    payload.pop("protocol_candidate_source_scan", None)

    restored = DesignLintReport.model_validate(payload)

    assert restored.schema_version == "38"
    stm32_finding = next(item for item in restored.findings if item.rule_id == RULE_ID)
    assert stm32_finding.subject.endswith("(tampered)")


def test_schema_39_rejects_omitted_stm32_finding(tmp_path: Path) -> None:
    report = _mapped_report(tmp_path)
    payload = report.model_dump(mode="python")
    payload["schema_version"] = "39"
    payload.pop("protocol_candidate_source_scan", None)
    payload["findings"] = tuple(item for item in payload["findings"] if item["rule_id"] != RULE_ID)

    with pytest.raises(ValueError, match="STM32 findings must match retained coverage sources"):
        DesignLintReport.model_validate(payload)
