"""Project-authored via annular-width minimum review tests."""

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
from kicad_tooling.hwrepo.pcb_drc_project_settings import (
    configured_minimum_via_annular_width_nm,
)
from kicad_tooling.hwrepo.pcb_via_annular_width_models import PcbViaAnnularWidthMap
from kicad_tooling.hwrepo.pcb_via_annular_width_review import (
    RULE_ID,
    via_annular_width_minimum_candidates,
)
from tests.design_lint_fixtures import coach
from tests.pcb_drill_minimum_support import PROJECT_RELATIVE, synthetic_pcb_settings_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-via-annular-width-minimum"
FIXTURE_SHA256 = {
    "control.kicad_pcb": "97a6305f55413caa7d56771c7082d68298f238e992f27eb3b27bfedf685305bf",
    "enforced.kicad_pro": "ef5096508800deeaa5182a57edd3aa23cb7f020c3766cc29b0b3a18c995706e7",
    "fault.kicad_pcb": "33b4a81dc913665c68e24329bd51c19f4fe06594e3b7b9adcc3325c8557d4a64",
    "underconfigured.kicad_pro": "ac07841865cc0e57425752fd55fd9765fea921d2a91b50d6fdbed8a3a1a19d14",
}


def _map(minimum_nm: int = 200_000) -> PcbViaAnnularWidthMap:
    return PcbViaAnnularWidthMap(
        basis="Synthetic reviewed via-plating capability contract",
        minimum_via_annular_width_nm=minimum_nm,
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
    requirement_map: PcbViaAnnularWidthMap | None = None,
):
    policy = DesignLintPolicy(pcb_via_annular_width_map=requirement_map or _map())
    return via_annular_width_minimum_candidates(root, config, policy, source_hashes)


def test_via_annular_evidence_rejects_changed_projection(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    candidate = _scan(root, config, hashes)[0]
    with pytest.raises(ValueError, match="source-bound projection"):
        replace(candidate, evidence={"source_sha256": ("0" * 64,)})


def test_via_annular_evidence_rejects_satisfied_requirement(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    source = _scan(root, config, hashes)[0].source_evidence
    with pytest.raises(ValueError, match="underconfigured floor"):
        replace(source, requirement=_map(source.configured_nm))


def test_synthetic_fixture_sources_match_reviewed_hashes() -> None:
    actual = {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in FIXTURE_SHA256
    }

    assert actual == FIXTURE_SHA256
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    assert all(value in readme for value in FIXTURE_SHA256.values())


def test_underconfigured_via_annular_minimum_is_source_bound_to_explicit_contract(
    tmp_path: Path,
) -> None:
    root, project, config, source_hashes = _project(tmp_path)

    candidates = _scan(root, config, source_hashes)

    assert len(candidates) == 1
    finding = candidates[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == (
        f"{PROJECT_RELATIVE}#board/design_settings/rules/min_via_annular_width"
    )
    assert "50000 nm" in finding.message
    assert "200000 nm" in finding.message
    assert finding.evidence == {
        "source_path": (PROJECT_RELATIVE,),
        "source_sha256": (digest(project),),
        "kicad_version": ("10.0.5",),
        "setting_path": ("board/design_settings/rules/min_via_annular_width",),
        "requirement_map_sha256": (digest_bytes(_map().model_dump_json().encode("utf-8")),),
        "requirement_basis": ("Synthetic reviewed via-plating capability contract",),
        "required_minimum_via_annular_width_nm": ("200000",),
        "configured_minimum_via_annular_width_nm": ("50000",),
    }


@pytest.mark.parametrize("minimum_nm", (200_000, 250_000))
def test_matching_or_stricter_minimum_is_a_valid_control(tmp_path: Path, minimum_nm: int) -> None:
    root, project, config, source_hashes = _project(tmp_path, "enforced.kicad_pro")
    if minimum_nm == 250_000:
        project.write_text(project.read_text().replace("0.2", "0.25"), encoding="utf-8")
        source_hashes = {PROJECT_RELATIVE: digest(project)}

    assert _scan(root, config, source_hashes, _map()) == ()


def test_missing_explicit_minimum_is_reviewed_as_unknown(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)
    project.write_text('{"board":{"design_settings":{"rules":{}}}}', encoding="utf-8")
    source_hashes = {PROJECT_RELATIVE: digest(project)}

    candidates = _scan(root, config, source_hashes)

    assert len(candidates) == 1
    assert candidates[0].evidence["configured_minimum_via_annular_width_nm"] == ("NOT_EXPLICIT",)
    assert "not explicitly present" in candidates[0].message


def test_missing_authored_requirement_is_not_applicable(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path)

    assert (
        via_annular_width_minimum_candidates(root, config, DesignLintPolicy(), source_hashes) == ()
    )


def test_setting_parser_uses_integer_nanometers_and_rejects_invalid_values() -> None:
    assert (
        configured_minimum_via_annular_width_nm(
            '{"board":{"design_settings":{"rules":{"min_via_annular_width":0.2}}}}'
        )
        == 200_000
    )
    assert (
        configured_minimum_via_annular_width_nm(
            '{"board":{"design_settings":{"rules":{"min_via_annular_width":0.0}}}}'
        )
        == 0
    )
    with pytest.raises(ValueError, match="non-negative finite"):
        configured_minimum_via_annular_width_nm(
            '{"board":{"design_settings":{"rules":{"min_via_annular_width":-0.1}}}}'
        )
    with pytest.raises(ValueError, match="integer-nanometer precision"):
        configured_minimum_via_annular_width_nm(
            '{"board":{"design_settings":{"rules":{"min_via_annular_width":0.0000001}}}}'
        )


@pytest.mark.parametrize(
    ("override", "expected_mode", "expected_disposition"),
    ((None, "review", "OPEN"), ("block", "block", "OPEN"), ("off", "off", "RULE_OFF")),
)
def test_project_policy_can_review_block_or_turn_off_candidate(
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
        "synthetic-via-annular-width-minimum",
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
        "synthetic-via-annular-width-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(),
        pcb_native_drc_candidates=(candidate,),
    )
    fingerprint = next(item.fingerprint for item in baseline.findings if item.rule_id == RULE_ID)

    report = evaluate(
        "synthetic-via-annular-width-minimum",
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
    project.write_text(project.read_text().replace("0.05", "0.1"), encoding="utf-8")

    with pytest.raises(ValueError, match="differ from source-bound"):
        _scan(root, config, source_hashes)


def test_json_key_order_preserves_review_semantics(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)
    first = _scan(root, config, source_hashes)[0]
    project.write_text(
        '{"meta":{"version":3},"board":{"design_settings":'
        '{"rules":{"min_via_annular_width":0.05,"min_via_diameter":0.3},'
        '"rule_severities":{"annular_width":"error"}}}}',
        encoding="utf-8",
    )
    source_hashes = {PROJECT_RELATIVE: digest(project)}

    reordered = _scan(root, config, source_hashes)[0]

    assert reordered.subject == first.subject
    assert reordered.message == first.message
    assert (
        reordered.evidence["configured_minimum_via_annular_width_nm"]
        == first.evidence["configured_minimum_via_annular_width_nm"]
    )
