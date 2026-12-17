"""Project-authored connection-width floor and source-bound evidence."""

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import NetlistContract, ProjectKind
from kicad_tooling.hwrepo.pcb_connection_width_minimum_models import PcbConnectionWidthMinimumMap
from kicad_tooling.hwrepo.pcb_connection_width_minimum_review import (
    RULE_ID,
    connection_width_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_drc_project_settings import configured_minimum_connection_width_nm
from tests.design_lint_fixtures import coach
from tests.pcb_drill_minimum_support import synthetic_pcb_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-connection-width-minimum"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _requirement(count: int = 150_000) -> PcbConnectionWidthMinimumMap:
    return PcbConnectionWidthMinimumMap(
        basis="Synthetic reviewed copper neck", minimum_connection_width_nm=count
    )


def _case(tmp_path: Path, setting: str = "underconfigured", version: str = "10.0.5"):
    return synthetic_pcb_settings_project(
        tmp_path, (FIXTURES / f"{setting}.kicad_pro").read_text(), version=version
    )


def test_underconfigured_width_retain_source_and_requirement(tmp_path: Path) -> None:
    root, project, config, hashes = _case(tmp_path)
    policy = DesignLintPolicy(pcb_connection_width_minimum_map=_requirement())
    (candidate,) = connection_width_minimum_candidates(root, config, policy, hashes)
    assert candidate.rule_id == RULE_ID
    assert candidate.evidence["source_sha256"] == (digest(project),)
    assert candidate.evidence["configured_minimum_connection_width_nm"] == ("100000",)
    assert candidate.evidence["required_minimum_connection_width_nm"] == ("150000",)
    with pytest.raises(ValueError, match="source-bound projection"):
        replace(candidate, evidence={})
    with pytest.raises(ValueError, match="underconfigured width"):
        replace(candidate.source_evidence, requirement=_requirement(100_000))


@pytest.mark.parametrize(
    ("setting", "count", "found"),
    [
        ("boundary", 150_000, False),
        ("enforced", 150_000, False),
        ("default", 1, True),
        ("disabled", 1, True),
        ("underconfigured", 150_000, True),
    ],
)
def test_width_floor_boundary_and_default(
    tmp_path: Path, setting: str, count: int, found: bool
) -> None:
    root, _, config, hashes = _case(tmp_path, setting)
    policy = DesignLintPolicy(pcb_connection_width_minimum_map=_requirement(count))
    candidates = connection_width_minimum_candidates(root, config, policy, hashes)
    assert bool(candidates) is found
    if setting == "default" and found:
        assert candidates[0].evidence["configured_minimum_connection_width_nm"] == ("NOT_EXPLICIT",)
        assert candidates[0].evidence["effective_minimum_connection_width_nm"] == ("0",)


def test_stale_settings_are_rejected(tmp_path: Path) -> None:
    root, project, config, hashes = _case(tmp_path)
    project.write_text("{}")
    with pytest.raises(ValueError, match="differ from source-bound"):
        connection_width_minimum_candidates(
            root, config, DesignLintPolicy(pcb_connection_width_minimum_map=_requirement()), hashes
        )


def test_missing_requirement_and_unreviewed_versions_are_out_of_scope(tmp_path: Path) -> None:
    root, _, config, hashes = _case(tmp_path, version="10.0.6")
    assert connection_width_minimum_candidates(root, config, DesignLintPolicy(), hashes) == ()
    policy = DesignLintPolicy(pcb_connection_width_minimum_map=_requirement())
    with pytest.raises(ValueError, match="do not support KiCad"):
        connection_width_minimum_candidates(root, config, policy, hashes)


def test_non_pcb_is_out_of_scope(tmp_path: Path) -> None:
    root, _, config, hashes = synthetic_pcb_settings_project(
        tmp_path, "{}", kind=ProjectKind.SCHEMATIC
    )
    policy = DesignLintPolicy(pcb_connection_width_minimum_map=_requirement())
    assert connection_width_minimum_candidates(root, config, policy, hashes) == ()


@pytest.mark.parametrize("value", [-1, 0.0000001, True, "2"])
def test_invalid_native_counts_are_rejected(value: object) -> None:
    import json

    document = json.dumps({"board": {"design_settings": {"rules": {"min_connection": value}}}})
    with pytest.raises(ValueError):
        configured_minimum_connection_width_nm(document)


@pytest.mark.parametrize("value", [0, 100_000_001, True, 2.5])
def test_invalid_authored_counts_are_rejected(value: object) -> None:
    with pytest.raises(ValidationError):
        PcbConnectionWidthMinimumMap.model_validate(
            {"basis": "Synthetic", "minimum_connection_width_nm": value}
        )


@pytest.mark.parametrize("mode", ["review", "block", "off", "ignore"])
def test_project_policy_controls_disposition(tmp_path: Path, mode: str) -> None:
    root, _, config, hashes = _case(tmp_path)
    policy = DesignLintPolicy(pcb_connection_width_minimum_map=_requirement())
    (candidate,) = connection_width_minimum_candidates(root, config, policy, hashes)
    netlist = coach(NetlistContract(components={}, nets={}))
    baseline = evaluate("synthetic", netlist, policy, pcb_native_drc_candidates=(candidate,))
    finding = next(item for item in baseline.findings if item.rule_id == RULE_ID)
    if mode == "ignore":
        policy = DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID, fingerprint=finding.fingerprint, reason="Synthetic exception"
                ),
            )
        )
    else:
        policy = DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Synthetic policy"),)
        )
    report = evaluate("synthetic", netlist, policy, pcb_native_drc_candidates=(candidate,))
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.disposition == {"off": "RULE_OFF", "ignore": "IGNORED"}.get(mode, "OPEN")
    if mode != "ignore":
        assert finding.mode == mode


def test_json_key_order_preserves_semantics(tmp_path: Path) -> None:
    root, project, config, hashes = _case(tmp_path)
    policy = DesignLintPolicy(pcb_connection_width_minimum_map=_requirement())
    (before,) = connection_width_minimum_candidates(root, config, policy, hashes)
    project.write_text('{"board":{"design_settings":{"rules":{"other":1,"min_connection":0.1}}}}')
    (after,) = connection_width_minimum_candidates(
        root, config, policy, {**hashes, next(iter(hashes)): digest(project)}
    )
    assert before.subject == after.subject
    assert before.message == after.message
    assert (
        before.evidence["effective_minimum_connection_width_nm"]
        == after.evidence["effective_minimum_connection_width_nm"]
    )
