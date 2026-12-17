"""Project-authored silkscreen text-thickness minimum regressions."""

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
from kicad_tooling.hwrepo.pcb_drc_project_settings import configured_minimum_text_thickness_nm
from kicad_tooling.hwrepo.pcb_silkscreen_text_thickness_minimum_models import (
    PcbSilkscreenTextThicknessMinimumMap,
)
from kicad_tooling.hwrepo.pcb_silkscreen_text_thickness_minimum_review import (
    RULE_ID,
    silkscreen_text_thickness_minimum_candidates,
)
from tests.design_lint_fixtures import coach
from tests.pcb_drill_minimum_support import PROJECT_RELATIVE, synthetic_pcb_settings_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-silkscreen-text-thickness-minimum"
BOARD_FIXTURE = FIXTURES.parent / "pcb-silkscreen-text-height-minimum/board.kicad_pcb"
FIXTURE_SHA256 = {
    "boundary.kicad_pro": "ed4f60009a4ef410a125b82c0d8adb71016c935fdd12d4367aec96b84afb5b39",
    "default.kicad_pro": "c512b13f603c8739364b93f9c2141ba59fbfb80e9cb793ff3da43a346c9a0ae3",
    "fault.kicad_pro": "ed4f60009a4ef410a125b82c0d8adb71016c935fdd12d4367aec96b84afb5b39",
    "native-boundary.kicad_pro": "6a599e2590b1e97bb6b2a59c3abf7a28b222d66d8b4c964a84127d01655781ac",
    "stricter.kicad_pro": "c29793a6e2f28b9972a405f469a423c990faf81a4f368365dc7e7162458ca013",
    "underconfigured.kicad_pro": "dd739aa233c1c5332a5091d2e52371b1d28d97d4f6c2fb1a3aa09f2853b47ac9",
}
BOARD_SHA256 = "3fc65c4c797671051ca318dfd7bcb766660141121b2c41708f0a19025a291e68"


def _map(minimum_nm: int = 100_000) -> PcbSilkscreenTextThicknessMinimumMap:
    return PcbSilkscreenTextThicknessMinimumMap(
        basis="Synthetic reviewed manufacturer text-thickness requirement",
        minimum_silkscreen_text_thickness_nm=minimum_nm,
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
    requirement_map: PcbSilkscreenTextThicknessMinimumMap | None = None,
):
    policy = DesignLintPolicy(pcb_silkscreen_text_thickness_minimum_map=requirement_map or _map())
    return silkscreen_text_thickness_minimum_candidates(root, config, policy, source_hashes)


def test_text_thickness_evidence_rejects_changed_projection(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    candidate = _scan(root, config, hashes)[0]
    with pytest.raises(ValueError, match="source-bound projection"):
        replace(candidate, evidence={"source_sha256": ("0" * 64,)})


def test_text_thickness_evidence_rejects_satisfied_requirement(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    source = _scan(root, config, hashes)[0].source_evidence
    with pytest.raises(ValueError, match="underconfigured floor"):
        replace(source, requirement=_map(source.configured_nm))


def test_synthetic_fixture_sources_match_reviewed_hashes() -> None:
    actual = {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in FIXTURE_SHA256
    }

    assert actual == FIXTURE_SHA256
    assert hashlib.sha256(BOARD_FIXTURE.read_bytes()).hexdigest() == BOARD_SHA256
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    assert all(value in readme for value in FIXTURE_SHA256.values())
    assert BOARD_SHA256 in readme


def test_underconfigured_text_thickness_is_bound_to_exact_project_source(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)

    candidates = _scan(root, config, source_hashes)

    assert len(candidates) == 1
    finding = candidates[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == (f"{PROJECT_RELATIVE}#board/design_settings/rules/min_text_thickness")
    assert "50000 nm" in finding.message
    assert "100000 nm" in finding.message
    assert finding.evidence == {
        "source_path": (PROJECT_RELATIVE,),
        "source_sha256": (digest(project),),
        "kicad_version": ("10.0.5",),
        "setting_path": ("board/design_settings/rules/min_text_thickness",),
        "requirement_map_sha256": (digest_bytes(_map().model_dump_json().encode("utf-8")),),
        "requirement_basis": (_map().basis,),
        "required_minimum_silkscreen_text_thickness_nm": ("100000",),
        "configured_minimum_silkscreen_text_thickness_nm": ("50000",),
    }


def test_absent_setting_requests_review_without_guessing_a_default(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path, "default.kicad_pro")

    candidates = _scan(root, config, source_hashes)

    assert len(candidates) == 1
    assert candidates[0].evidence["configured_minimum_silkscreen_text_thickness_nm"] == (
        "NOT_EXPLICIT",
    )


@pytest.mark.parametrize(
    ("settings", "minimum_nm"),
    (("boundary.kicad_pro", 100_000), ("stricter.kicad_pro", 120_000)),
)
def test_matching_or_stricter_project_floor_is_quiet(
    tmp_path: Path, settings: str, minimum_nm: int
) -> None:
    root, _, config, source_hashes = _project(tmp_path, settings)

    assert _scan(root, config, source_hashes, _map(minimum_nm)) == ()


def test_missing_requirement_is_not_applicable(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path)

    assert (
        silkscreen_text_thickness_minimum_candidates(
            root, config, DesignLintPolicy(), source_hashes
        )
        == ()
    )


@pytest.mark.parametrize(
    ("source", "error"),
    (
        (
            '{"board":{"design_settings":{"rules":{"min_text_thickness":-0.1}}}}',
            "non-negative finite",
        ),
        (
            '{"board":{"design_settings":{"rules":{"min_text_thickness":0.0000001}}}}',
            "integer-nanometer precision",
        ),
        (
            '{"board":{"design_settings":{"rules":{"min_text_thickness":NaN}}}}',
            "Invalid JSON number",
        ),
        (
            '{"board":{"design_settings":{"rules":{"min_text_thickness":"0.1"}}}}',
            "Input should be a valid number",
        ),
    ),
)
def test_project_setting_parser_rejects_invalid_values(source: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        configured_minimum_text_thickness_nm(source)


@pytest.mark.parametrize("version", ("9.0.7", "10.0.6", "11.0.0"))
def test_unreviewed_native_versions_are_rejected(tmp_path: Path, version: str) -> None:
    root, _, config, source_hashes = _project(tmp_path, version=version)

    with pytest.raises(ValueError, match="do not support KiCad"):
        _scan(root, config, source_hashes)


def test_non_pcb_project_is_out_of_scope(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path, kind=ProjectKind.SCHEMATIC)

    assert _scan(root, config, source_hashes) == ()


def test_unhashed_or_stale_project_settings_are_rejected(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)
    with pytest.raises(ValueError, match="outside source-bound"):
        _scan(root, config, {})

    project.write_text(
        project.read_text(encoding="utf-8").replace("0.05", "0.06"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="differ from source-bound"):
        _scan(root, config, source_hashes)


@pytest.mark.parametrize(
    ("override", "expected_mode", "expected_disposition"),
    ((None, "review", "OPEN"), ("block", "block", "OPEN"), ("off", "off", "RULE_OFF")),
)
def test_project_policy_controls_review_block_and_off_modes(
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
        else (DesignLintRuleOverride(rule_id=RULE_ID, mode=override, reason="Synthetic test"),)
    )
    report = evaluate(
        "synthetic-silkscreen-text-thickness-minimum",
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
        "synthetic-silkscreen-text-thickness-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(),
        pcb_native_drc_candidates=(candidate,),
    )
    fingerprint = next(item.fingerprint for item in baseline.findings if item.rule_id == RULE_ID)
    report = evaluate(
        "synthetic-silkscreen-text-thickness-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=fingerprint,
                    reason="Synthetic exact-fingerprint review",
                ),
            )
        ),
        pcb_native_drc_candidates=(candidate,),
    )

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.disposition == "IGNORED"


def test_json_key_order_preserves_review_semantics(tmp_path: Path) -> None:
    reordered = '{"board":{"design_settings":{"rules":{"min_text_thickness":0.05}},"meta":{}}}'
    root, _, config, source_hashes = _project(tmp_path)
    first_candidate = _scan(root, config, source_hashes)[0]
    root, _, config, source_hashes = synthetic_pcb_settings_project(
        tmp_path / "reordered", reordered
    )

    second_candidate = _scan(root, config, source_hashes)[0]

    assert first_candidate.rule_id == second_candidate.rule_id
    assert first_candidate.subject == second_candidate.subject
    assert first_candidate.message == second_candidate.message
    assert (
        first_candidate.evidence["configured_minimum_silkscreen_text_thickness_nm"]
        == (second_candidate.evidence["configured_minimum_silkscreen_text_thickness_nm"])
    )
