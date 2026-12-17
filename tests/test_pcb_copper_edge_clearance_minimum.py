"""Project-authored copper-to-edge minimum review and source-binding tests."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest, digest_bytes
from kicad_tooling.hwrepo.models import NetlistContract, ProjectConfig, ProjectKind
from kicad_tooling.hwrepo.pcb_copper_edge_clearance_minimum_models import (
    PcbCopperEdgeClearanceMinimumMap,
)
from kicad_tooling.hwrepo.pcb_copper_edge_clearance_minimum_review import (
    RULE_ID,
    copper_edge_clearance_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_drc_project_settings import (
    configured_minimum_copper_edge_clearance_nm,
)
from tests.design_lint_fixtures import coach
from tests.pcb_drill_minimum_support import PROJECT_RELATIVE, synthetic_pcb_settings_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-copper-edge-clearance-minimum"
FIXTURE_SHA256 = {
    "board.kicad_pcb": "d53f9258980cd8031cc9fa3c4a84e5a565bcbc30822e8c7eba8971cf09f5f5d2",
    "boundary.kicad_pro": "b3f1d9b8997c60c19bc59cf0fd129a45cd8e7379e0b63e94142f94dd521a6183",
    "default.kicad_pro": "289c5d03b70dd3fec39369a06583ed9c43c822b7e6ecacf86704b9ff746707f0",
    "enforced.kicad_pro": "048bd8b04909e7885c8cbf7680daa849e644064710090ab9a52616291a2d9e7a",
    "underconfigured.kicad_pro": "36e6341d06b033297886e4a4bc171b65ae163757ed2453f541d260ff5cd38f28",
}


def _map(minimum_nm: int = 300_000) -> PcbCopperEdgeClearanceMinimumMap:
    return PcbCopperEdgeClearanceMinimumMap(
        basis="Synthetic reviewed board-edge fabrication capability",
        minimum_copper_edge_clearance_nm=minimum_nm,
    )


def _project(
    tmp_path: Path,
    settings: str = "underconfigured.kicad_pro",
    *,
    version: str = "10.0.5",
    kind: ProjectKind = ProjectKind.PCB,
) -> tuple[Path, Path, ProjectConfig, Mapping[str, str]]:
    return synthetic_pcb_settings_project(
        tmp_path,
        (FIXTURES / settings).read_text(encoding="utf-8"),
        version=version,
        kind=kind,
    )


def _scan(
    root: Path,
    config: ProjectConfig,
    source_hashes: Mapping[str, str],
    requirement_map: PcbCopperEdgeClearanceMinimumMap | None = None,
):
    policy = DesignLintPolicy(pcb_copper_edge_clearance_minimum_map=requirement_map or _map())
    return copper_edge_clearance_minimum_candidates(root, config, policy, source_hashes)


def test_synthetic_fixture_sources_match_reviewed_hashes() -> None:
    actual = {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in FIXTURE_SHA256
    }

    assert actual == FIXTURE_SHA256
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    assert all(value in readme for value in FIXTURE_SHA256.values())


def test_underconfigured_edge_clearance_is_bound_to_project_requirement(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)

    candidates = _scan(root, config, source_hashes)

    assert len(candidates) == 1
    finding = candidates[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == (
        f"{PROJECT_RELATIVE}#board/design_settings/rules/min_copper_edge_clearance"
    )
    assert "200000 nm" in finding.message
    assert "300000 nm" in finding.message
    assert finding.evidence == {
        "source_path": (PROJECT_RELATIVE,),
        "source_sha256": (digest(project),),
        "kicad_version": ("10.0.5",),
        "setting_path": ("board/design_settings/rules/min_copper_edge_clearance",),
        "requirement_map_sha256": (digest_bytes(_map().model_dump_json().encode("utf-8")),),
        "requirement_basis": ("Synthetic reviewed board-edge fabrication capability",),
        "required_minimum_copper_edge_clearance_nm": ("300000",),
        "configured_minimum_copper_edge_clearance_nm": ("200000",),
        "effective_minimum_copper_edge_clearance_nm": ("200000",),
    }


def test_copper_edge_candidate_rejects_changed_projection(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    finding = _scan(root, config, hashes)[0]
    assert finding.source_evidence.configured_nm == 200_000
    with pytest.raises(ValueError, match="source-bound projection"):
        replace(finding, evidence={"source_sha256": ("0" * 64,)})


def test_copper_edge_evidence_rejects_a_satisfied_requirement(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path, "enforced.kicad_pro")
    source = _scan(root, config, hashes, _map(1_000_000))[0].source_evidence
    with pytest.raises(ValueError, match="underconfigured floor"):
        replace(source, requirement=_map(100_000))


@pytest.mark.parametrize("settings", ("boundary.kicad_pro", "enforced.kicad_pro"))
def test_matching_or_stricter_edge_clearance_is_a_valid_control(
    tmp_path: Path, settings: str
) -> None:
    root, _, config, source_hashes = _project(tmp_path, settings)

    assert _scan(root, config, source_hashes) == ()


def test_missing_explicit_edge_floor_uses_audited_native_default_when_sufficient(
    tmp_path: Path,
) -> None:
    root, _, config, source_hashes = _project(tmp_path, "default.kicad_pro")

    assert _scan(root, config, source_hashes) == ()


def test_missing_explicit_edge_floor_is_reviewed_when_default_is_weaker_than_requirement(
    tmp_path: Path,
) -> None:
    root, _, config, source_hashes = _project(tmp_path, "default.kicad_pro")

    candidates = _scan(root, config, source_hashes, _map(600_000))

    assert len(candidates) == 1
    assert candidates[0].evidence["configured_minimum_copper_edge_clearance_nm"] == (
        "NOT_EXPLICIT",
    )
    assert candidates[0].evidence["effective_minimum_copper_edge_clearance_nm"] == ("500000",)
    assert "10.0.5's effective default" in candidates[0].message
    assert "600000 nm" in candidates[0].message


def test_missing_requirement_is_not_applicable(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path)

    assert (
        copper_edge_clearance_minimum_candidates(root, config, DesignLintPolicy(), source_hashes)
        == ()
    )


def test_setting_parser_converts_to_integer_nanometers_and_rejects_invalid_values() -> None:
    assert (
        configured_minimum_copper_edge_clearance_nm(
            '{"board":{"design_settings":{"rules":{"min_copper_edge_clearance":0.3}}}}'
        )
        == 300_000
    )
    with pytest.raises(ValueError, match="non-negative finite"):
        configured_minimum_copper_edge_clearance_nm(
            '{"board":{"design_settings":{"rules":{"min_copper_edge_clearance":-0.1}}}}'
        )
    with pytest.raises(ValueError, match="integer-nanometer precision"):
        configured_minimum_copper_edge_clearance_nm(
            '{"board":{"design_settings":{"rules":{"min_copper_edge_clearance":0.0000001}}}}'
        )


@pytest.mark.parametrize(
    ("override", "expected_mode", "expected_disposition"),
    ((None, "review", "OPEN"), ("block", "block", "OPEN"), ("off", "off", "RULE_OFF")),
)
def test_project_policy_controls_review_mode(
    tmp_path: Path,
    override: str | None,
    expected_mode: str,
    expected_disposition: str,
) -> None:
    root, _, config, source_hashes = _project(tmp_path)
    candidate = _scan(root, config, source_hashes)[0]
    policy = DesignLintPolicy(
        rules=()
        if override is None
        else (
            DesignLintRuleOverride(
                rule_id=RULE_ID, mode=override, reason="Synthetic project decision"
            ),
        )
    )

    report = evaluate(
        "synthetic-copper-edge-clearance-minimum",
        coach(NetlistContract(components={}, nets={})),
        policy,
        pcb_native_drc_candidates=(candidate,),
    )

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.mode == expected_mode
    assert finding.disposition == expected_disposition


def test_exact_fingerprint_ignore_is_supported(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path)
    candidate = _scan(root, config, source_hashes)[0]
    baseline = evaluate(
        "synthetic-copper-edge-clearance-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(),
        pcb_native_drc_candidates=(candidate,),
    )
    fingerprint = next(item.fingerprint for item in baseline.findings if item.rule_id == RULE_ID)

    report = evaluate(
        "synthetic-copper-edge-clearance-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=fingerprint,
                    reason="Synthetic project-approved exception",
                ),
            )
        ),
        pcb_native_drc_candidates=(candidate,),
    )

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.disposition == "IGNORED"


@pytest.mark.parametrize("version", ("9.0.7", "10.0.6", "11.0.0"))
def test_unreviewed_native_versions_are_rejected(tmp_path: Path, version: str) -> None:
    root, _, config, source_hashes = _project(tmp_path, version=version)

    with pytest.raises(ValueError, match="do not support KiCad"):
        _scan(root, config, source_hashes)


def test_non_pcb_project_is_out_of_scope(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path, kind=ProjectKind.SCHEMATIC)

    assert _scan(root, config, source_hashes) == ()


def test_stale_project_settings_are_rejected(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)
    project.write_text(project.read_text().replace("0.2", "0.25"), encoding="utf-8")

    with pytest.raises(ValueError, match="differ from source-bound"):
        _scan(root, config, source_hashes)


def test_json_key_order_preserves_review_semantics(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)
    first = _scan(root, config, source_hashes)[0]
    project.write_text(
        '{"meta":{"version":3},"board":{"design_settings":'
        '{"rules":{"min_copper_edge_clearance":0.2,"min_clearance":0.3},'
        '"rule_severities":{"copper_edge_clearance":"error"}}}}',
        encoding="utf-8",
    )
    source_hashes = {PROJECT_RELATIVE: digest(project)}

    reordered = _scan(root, config, source_hashes)[0]

    assert reordered.subject == first.subject
    assert reordered.message == first.message
    assert (
        reordered.evidence["configured_minimum_copper_edge_clearance_nm"]
        == first.evidence["configured_minimum_copper_edge_clearance_nm"]
    )
