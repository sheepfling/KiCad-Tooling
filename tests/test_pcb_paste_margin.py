"""Signed paste margin boundaries, override precedence and source binding."""

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_paste_margin_models import PcbPasteMarginMap
from kicad_tooling.hwrepo.pcb_paste_margin_review import RULE_ID, paste_margin_candidates
from kicad_tooling.hwrepo.pcb_paste_margin_source import paste_margin_settings
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-paste-margin"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        pcb_paste_margin_map=PcbPasteMarginMap(
            basis="Synthetic reviewed paste margin",
            minimum_margin_nm=-50_000,
            maximum_margin_nm=0,
        )
    )


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("negative", True),
        ("boundary", False),
        ("excess", True),
        ("absent", False),
    ],
)
def test_paste_margin_range_and_source_binding(tmp_path: Path, name: str, expected: bool) -> None:
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text(encoding="utf-8")
    )
    findings = paste_margin_candidates(root, config, policy(), hashes)
    assert bool(findings) is expected
    if findings:
        assert findings[0].evidence["source_sha256"] == (digest(board),)
        with pytest.raises(ValueError, match="source-bound projection"):
            replace(findings[0], evidence={})
    board.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="differ from source-bound"):
        paste_margin_candidates(root, config, policy(), hashes)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("overrides", (("J1.1", 0, "pad"), ("J2.1", -150000, "pad"))),
        ("inherited", (("J1.1", 0, "pad"),)),
    ],
)
def test_paste_margin_override_precedence(
    name: str, expected: tuple[tuple[str, int, str], ...]
) -> None:
    _, overrides = paste_margin_settings(
        (FIXTURES / f"{name}.kicad_pcb").read_text(encoding="utf-8")
    )
    assert overrides == expected


def test_paste_margin_pad_finding_is_scoped(tmp_path: Path) -> None:
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / "overrides.kicad_pcb").read_text(encoding="utf-8")
    )
    findings = paste_margin_candidates(root, config, policy(), hashes)
    assert len(findings) == 1
    assert findings[0].evidence["pad_endpoint"] == ("J2.1",)
    assert findings[0].evidence["effective_margin_nm"] == ("-150000",)


@pytest.mark.parametrize("value", ["nan", "0.0000001", '"0.1"', "1 2"])
def test_invalid_paste_margin_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        paste_margin_settings(f"(kicad_pcb (setup (pad_to_paste_clearance {value})))")


def test_invalid_range_and_missing_policy() -> None:
    with pytest.raises(ValidationError):
        PcbPasteMarginMap(basis="Synthetic", minimum_margin_nm=1, maximum_margin_nm=0)
    assert paste_margin_settings("(kicad_pcb (setup) (general (thickness 2)))") == (None, ())


def test_unrelated_fields_preserve_margin() -> None:
    source = "(kicad_pcb (setup (pad_to_paste_clearance -0.05)))"
    changed = source.replace("(setup", "(general (thickness 2)) (setup")
    assert paste_margin_settings(source) == paste_margin_settings(changed) == (-50000, ())
