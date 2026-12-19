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
    with pytest.raises(ValueError, match="source-bound"):
        schematic_mixed_label_scope_candidates(
            tmp_path,
            "synthetic.kicad_sch",
            ".",
            {"synthetic.kicad_sch": "c" * 64},
            "b" * 64,
            "10.0.5",
            (override,),
        )


def test_repeated_scan_is_stable() -> None:
    source = (FIXTURES / "fault.kicad_sch").read_bytes()
    assert _evidence(source) == _evidence(source)
