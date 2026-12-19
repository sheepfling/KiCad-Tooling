"""Exercise independent net-class gap parsing and source evidence."""

import json

import pytest

from kicad_tooling.hwrepo.design_lint_pcb_netclass_diff_pair_gap_evidence import (
    NetclassDiffPairGapEvidence,
    NetclassDiffPairGapScan,
)
from kicad_tooling.hwrepo.evidence import digest_bytes
from kicad_tooling.hwrepo.pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from kicad_tooling.hwrepo.pcb_netclass_diff_pair_gap import (
    NetclassDiffPairGapBelowFloor,
    netclass_diff_pair_gaps_below_floor,
)
from kicad_tooling.hwrepo.pcb_netclass_diff_pair_width import netclass_diff_pair_widths_below_floor

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_diff_pair_gap_below_minimum"),
]


def test_gap_and_width_parsing_are_independent() -> None:
    document = json.dumps(
        {
            "net_settings": {
                "classes": [{"name": "A", "diff_pair_gap": "invalid", "diff_pair_width": 0.1}]
            },
            "board": {"design_settings": {"rules": {"min_clearance": 0.2, "min_track_width": 0.2}}},
        }
    )
    assert netclass_diff_pair_widths_below_floor(document)
    with pytest.raises(ValueError):
        netclass_diff_pair_gaps_below_floor(document)
    repaired = document.replace('"invalid"', "0.1").replace(
        '"diff_pair_width": 0.1', '"diff_pair_width": "invalid"'
    )
    assert netclass_diff_pair_gaps_below_floor(repaired)
    with pytest.raises(ValueError):
        netclass_diff_pair_widths_below_floor(repaired)


def test_gap_evidence_rejects_fabricated_dimensions() -> None:
    document = '{"net_settings":{"classes":[{"name":"A","diff_pair_gap":0.1}]},"board":{"design_settings":{"rules":{"min_clearance":0.2}}}}'
    source = SourceBoundPcbDrcProjectSettings(
        "board.kicad_pro", digest_bytes(document.encode()), "10.0.5", document
    )
    scan = NetclassDiffPairGapScan(source)
    (gap,) = scan.gaps
    assert NetclassDiffPairGapEvidence(scan, gap).gap == gap
    with pytest.raises(ValueError, match="match source evidence"):
        NetclassDiffPairGapEvidence(scan, NetclassDiffPairGapBelowFloor("A", 1, 200_000))
