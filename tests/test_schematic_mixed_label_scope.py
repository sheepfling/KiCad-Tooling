"""Review local/global label scope using source schematic evidence."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_schematic_label_scope import (
    schematic_mixed_label_scope_candidates,
)
from kicad_tooling.hwrepo.schematic_mixed_label_scope import mixed_label_scope_evidence

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/schematic-global-local-name"


def _evidence(source: bytes):
    return mixed_label_scope_evidence(
        source,
        schematic="synthetic.kicad_sch",
        schematic_sha256=sha256(source).hexdigest(),
        tree_sha256="a" * 64,
        sheet_instance_path="/synthetic",
        netlist_sha256="b" * 64,
        kicad_version="10.0.5",
    )


def test_local_and_global_same_text_requires_review() -> None:
    (evidence,) = _evidence((FIXTURES / "fault.kicad_sch").read_bytes())
    assert evidence.label == "DATA"
    assert len(evidence.local_uuids) == len(evidence.global_uuids) == 1
    assert evidence.local_uuids != evidence.global_uuids


def test_distinct_local_and_global_labels_are_quiet() -> None:
    assert not _evidence((FIXTURES / "control.kicad_sch").read_bytes())


def test_project_opt_in_requires_current_source(tmp_path: Path) -> None:
    source = (FIXTURES / "fault.kicad_sch").read_bytes()
    (tmp_path / "synthetic.kicad_sch").write_bytes(source)
    hashes = {"synthetic.kicad_sch": sha256(source).hexdigest()}
    override = DesignLintRuleOverride(
        rule_id="schematic.mixed_label_scope", mode="review", reason="Synthetic"
    )
    assert not schematic_mixed_label_scope_candidates(
        tmp_path, "synthetic.kicad_sch", ".", hashes, "b" * 64, "10.0.5", ()
    )
    (finding,) = schematic_mixed_label_scope_candidates(
        tmp_path, "synthetic.kicad_sch", ".", hashes, "b" * 64, "10.0.5", (override,)
    )
    assert finding.rule_id == "schematic.mixed_label_scope"
    (incomplete,) = schematic_mixed_label_scope_candidates(
        tmp_path,
        "synthetic.kicad_sch",
        ".",
        {"synthetic.kicad_sch": "c" * 64},
        "b" * 64,
        "10.0.5",
        (override,),
    )
    assert incomplete.evidence["scan_state"] == ("incomplete",)
    assert "source-bound" in incomplete.evidence["issue"][0]
    assert incomplete.evidence["expected_schematic_sha256"] == ("c" * 64,)


@pytest.mark.parametrize("failure", ["missing", "version", "format"])
def test_incomplete_scan_remains_visible(tmp_path: Path, failure: str) -> None:
    source = (FIXTURES / "fault.kicad_sch").read_bytes()
    if failure == "format":
        source = source.replace(b"(version 20231120)", b"(version 20990101)", 1)
    if failure != "missing":
        (tmp_path / "synthetic.kicad_sch").write_bytes(source)
    override = DesignLintRuleOverride(
        rule_id="schematic.mixed_label_scope", mode="block", reason="Synthetic"
    )
    (finding,) = schematic_mixed_label_scope_candidates(
        tmp_path,
        "synthetic.kicad_sch",
        ".",
        {"synthetic.kicad_sch": sha256(source).hexdigest()},
        None,
        "11.0.0" if failure == "version" else "10.0.5",
        (override,),
    )
    assert finding.evidence["scan_state"] == ("incomplete",)
    assert finding.evidence["netlist_sha256"] == ("<unavailable>",)


def test_repeated_scan_is_stable() -> None:
    source = (FIXTURES / "fault.kicad_sch").read_bytes()
    assert _evidence(source) == _evidence(source)


def test_unknown_schematic_format_and_changed_digest_are_rejected() -> None:
    source = (FIXTURES / "fault.kicad_sch").read_bytes()
    changed = source.replace(b"(version 20231120)", b"(version 20990101)", 1)
    with pytest.raises(ValueError, match="outside the supported"):
        _evidence(changed)
    with pytest.raises(ValueError, match="bound digest"):
        mixed_label_scope_evidence(
            source,
            schematic="synthetic",
            schematic_sha256="c" * 64,
            tree_sha256="a" * 64,
            sheet_instance_path="/",
            netlist_sha256=None,
            kicad_version="10.0.5",
        )


def test_reused_sheet_labels_keep_distinct_occurrence_paths(tmp_path: Path) -> None:
    root = (FIXTURES.parent / "repeated-sheet/repeated-sheet-root.kicad_sch").read_bytes()
    child = (FIXTURES / "fault.kicad_sch").read_bytes()
    (tmp_path / "root.kicad_sch").write_bytes(root)
    (tmp_path / "repeated-channel.kicad_sch").write_bytes(child)
    hashes = {
        "root.kicad_sch": sha256(root).hexdigest(),
        "repeated-channel.kicad_sch": sha256(child).hexdigest(),
    }
    override = DesignLintRuleOverride(
        rule_id="schematic.mixed_label_scope", mode="review", reason="Synthetic"
    )
    findings = schematic_mixed_label_scope_candidates(
        tmp_path, "root.kicad_sch", ".", hashes, "b" * 64, "10.0.5", (override,)
    )
    assert len(findings) == 2
    assert len({item.evidence["sheet_instance_path"] for item in findings}) == 2
    assert {item.evidence["schematic_sha256"] for item in findings} == {
        (sha256(child).hexdigest(),)
    }
