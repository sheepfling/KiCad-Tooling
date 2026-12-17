"""Project-authored silkscreen text-height minimum review regressions."""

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
from kicad_tooling.hwrepo.pcb_drc_project_settings import configured_minimum_text_height_nm
from kicad_tooling.hwrepo.pcb_silkscreen_text_height_minimum_models import (
    PcbSilkscreenTextHeightMinimumMap,
)
from kicad_tooling.hwrepo.pcb_silkscreen_text_height_minimum_review import (
    RULE_ID,
    silkscreen_text_height_minimum_candidates,
)
from tests.design_lint_fixtures import coach
from tests.pcb_drill_minimum_support import PROJECT_RELATIVE, synthetic_pcb_settings_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-silkscreen-text-height-minimum"
FIXTURE_SHA256 = {
    "board.kicad_pcb": "3fc65c4c797671051ca318dfd7bcb766660141121b2c41708f0a19025a291e68",
    "boundary.kicad_pro": "5d6c751226e13bfcbe1c0f147c9c7a1afc2666e45a3ba07c7c2707964d37db68",
    "default.kicad_pro": "c512b13f603c8739364b93f9c2141ba59fbfb80e9cb793ff3da43a346c9a0ae3",
    "fault.kicad_pro": "ff4383884bca2b6dc89a8b4353b20ae17b7748cbd5f0cf22b4f8ef833e3e692b",
    "underconfigured.kicad_pro": "8e55e51a7a43b80ac09e70266075a6b7e4f47c1337a3a8bc18cda7c0e2ede3f6",
}


def _map(minimum_nm: int = 300_000) -> PcbSilkscreenTextHeightMinimumMap:
    return PcbSilkscreenTextHeightMinimumMap(
        basis="Synthetic reviewed manufacturer silkscreen text-height requirement",
        minimum_silkscreen_text_height_nm=minimum_nm,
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
    requirement_map: PcbSilkscreenTextHeightMinimumMap | None = None,
):
    policy = DesignLintPolicy(pcb_silkscreen_text_height_minimum_map=requirement_map or _map())
    return silkscreen_text_height_minimum_candidates(root, config, policy, source_hashes)


def test_synthetic_fixture_sources_match_reviewed_hashes() -> None:
    actual = {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in FIXTURE_SHA256
    }

    assert actual == FIXTURE_SHA256
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    assert all(value in readme for value in FIXTURE_SHA256.values())


def test_text_height_evidence_rejects_changed_projection(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    candidate = _scan(root, config, hashes)[0]
    with pytest.raises(ValueError, match="source-bound projection"):
        replace(candidate, evidence={"source_sha256": ("0" * 64,)})


def test_text_height_evidence_rejects_satisfied_requirement(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    source = _scan(root, config, hashes)[0].source_evidence
    with pytest.raises(ValueError, match="underconfigured floor"):
        replace(source, requirement=_map(source.configured_nm))


def test_underconfigured_text_height_is_bound_to_exact_project_source(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)

    candidates = _scan(root, config, source_hashes)

    assert len(candidates) == 1
    finding = candidates[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == (f"{PROJECT_RELATIVE}#board/design_settings/rules/min_text_height")
    assert "200000 nm" in finding.message
    assert "300000 nm" in finding.message
    assert finding.evidence == {
        "source_path": (PROJECT_RELATIVE,),
        "source_sha256": (digest(project),),
        "kicad_version": ("10.0.5",),
        "setting_path": ("board/design_settings/rules/min_text_height",),
        "requirement_map_sha256": (digest_bytes(_map().model_dump_json().encode("utf-8")),),
        "requirement_basis": (
            "Synthetic reviewed manufacturer silkscreen text-height requirement",
        ),
        "required_minimum_silkscreen_text_height_nm": ("300000",),
        "configured_minimum_silkscreen_text_height_nm": ("200000",),
    }


def test_absent_setting_requests_review_without_guessing_a_default(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path, "default.kicad_pro")

    finding = _scan(root, config, source_hashes)[0]

    assert finding.evidence["configured_minimum_silkscreen_text_height_nm"] == ("NOT_EXPLICIT",)
    assert "not explicitly configured" in finding.message
    assert "default" not in finding.message.lower()


@pytest.mark.parametrize(
    ("settings", "minimum_nm"),
    (("boundary.kicad_pro", 300_000), ("fault.kicad_pro", 400_000)),
)
def test_matching_or_stricter_project_floor_is_quiet(
    tmp_path: Path, settings: str, minimum_nm: int
) -> None:
    root, _, config, source_hashes = _project(tmp_path, settings)

    assert _scan(root, config, source_hashes, _map(minimum_nm)) == ()


def test_missing_requirement_is_not_applicable(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path)

    assert (
        silkscreen_text_height_minimum_candidates(root, config, DesignLintPolicy(), source_hashes)
        == ()
    )


@pytest.mark.parametrize(
    ("source", "error"),
    (
        ('{"board":{"design_settings":{"rules":{"min_text_height":-0.1}}}}', "non-negative finite"),
        (
            '{"board":{"design_settings":{"rules":{"min_text_height":0.0000001}}}}',
            "integer-nanometer precision",
        ),
        ('{"board":{"design_settings":{"rules":{"min_text_height":NaN}}}}', "Invalid JSON number"),
        (
            '{"board":{"design_settings":{"rules":{"min_text_height":"0.3"}}}}',
            "Input should be a valid number",
        ),
    ),
)
def test_project_setting_parser_rejects_invalid_values(source: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        configured_minimum_text_height_nm(source)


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

    project.write_text(project.read_text(encoding="utf-8").replace("0.2", "0.25"), encoding="utf-8")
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
        "synthetic-silkscreen-text-height-minimum",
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
        "synthetic-silkscreen-text-height-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(),
        pcb_native_drc_candidates=(candidate,),
    )
    fingerprint = next(item.fingerprint for item in baseline.findings if item.rule_id == RULE_ID)
    report = evaluate(
        "synthetic-silkscreen-text-height-minimum",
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
    assert finding.reason == "Synthetic project-approved exception"


def test_json_key_order_preserves_review_semantics(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)
    first = _scan(root, config, source_hashes)[0]
    project.write_text(
        '{"meta":{"version":3},"board":{"design_settings":{"rule_severities":{},'
        '"rules":{"min_text_height":0.2,"min_track_width":0.3}}}}',
        encoding="utf-8",
    )
    source_hashes = {PROJECT_RELATIVE: digest(project)}

    reordered = _scan(root, config, source_hashes)[0]

    assert reordered.subject == first.subject
    assert reordered.message == first.message
    assert (
        reordered.evidence["configured_minimum_silkscreen_text_height_nm"]
        == first.evidence["configured_minimum_silkscreen_text_height_nm"]
    )
