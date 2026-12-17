"""Track-width reports retain and validate native net identities."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthCoverageEntry
from tests.test_pcb_track_width import RULE, coach, coverage, mapping, requirement, snapshot, track

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_wide_findings_identify_each_native_net() -> None:
    spec = mapping(requirement(net="*", minimum_um=251))
    unassigned = track("002", "GND", 250_000).model_copy(update={"net": None})
    measured = coverage(spec, snapshot(track("001", "VDD", 250_000), unassigned))
    assert [item.net for item in measured.entries[0].tracks] == ["VDD", None]
    report = evaluate(
        "synthetic-width",
        coach(),
        DesignLintPolicy(pcb_track_width_map=spec),
        pcb_track_width_coverage=measured,
    )
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert "net VDD" in finding.evidence["measured_tracks"][0]
    assert "net UNASSIGNED" in finding.evidence["measured_tracks"][1]


def test_exact_net_scope_rejects_foreign_or_unassigned_measurements() -> None:
    entry = coverage(mapping(requirement()), snapshot(track("001", "VDD", 250_000))).entries[0]
    for net in ("GND", None):
        altered = entry.tracks[0].model_copy(update={"net": net})
        with pytest.raises(ValidationError, match="requested net"):
            PcbTrackWidthCoverageEntry.model_validate({**entry.model_dump(), "tracks": (altered,)})
