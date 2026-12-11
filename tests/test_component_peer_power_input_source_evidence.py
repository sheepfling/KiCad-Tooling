"""Source binding for partial peer power-input open findings."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_peer_pin_evaluation import (
    component_peer_pin_assignment_scans,
)
from kicad_tooling.hwrepo.component_power_input_peer_scan import (
    scan_component_peer_power_input_open_assignments,
)
from kicad_tooling.hwrepo.design_lint_component_peer_candidates import (
    component_peer_candidates,
)
from kicad_tooling.hwrepo.design_lint_component_power_input_open_candidate_evidence import (
    ComponentPowerInputOpenAssignmentScan,
    ComponentPowerInputOpenCandidate,
    capture_component_power_input_open_scan,
    project_component_power_input_open_evidence,
)
from tests.component_peer_power_input_support import (
    NAMED_PEER_POWER_INPUT_OPEN_RULE_ID,
    named_peer_power_input_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


@pytest.mark.design_lint_rule(rule_id=NAMED_PEER_POWER_INPUT_OPEN_RULE_ID)
def test_open_assignment_candidate_retains_exact_scan_and_rejects_source_drift() -> None:
    observed = named_peer_power_input_netlist()
    scans = component_peer_pin_assignment_scans(observed)
    source_scan = capture_component_power_input_open_scan(
        observed,
        scans.power_input_open_assignment,
    )
    finding = source_scan.scan.outliers[0]
    candidate = ComponentPowerInputOpenCandidate.from_scan(
        source_scan,
        finding,
        subject="Synthetic named peer pin 1",
        message="Review the source pinout.",
    )

    assert candidate.rule_id == NAMED_PEER_POWER_INPUT_OPEN_RULE_ID
    assert candidate.source_evidence.scan is source_scan
    assert candidate.source_evidence.finding is finding
    assert candidate.evidence["open_peer_pins"] == ("U2.1",)

    with pytest.raises(ValueError, match="exact source scan"):
        ComponentPowerInputOpenCandidate.from_scan(
            source_scan,
            replace(finding),
            subject="Detached finding",
            message="Review the source pinout.",
        )

    with pytest.raises(ValueError, match="exact source scan"):
        ComponentPowerInputOpenCandidate.from_scan(
            ComponentPowerInputOpenAssignmentScan.capture(
                observed,
                scan_component_peer_power_input_open_assignments(observed),
            ),
            finding,
            subject="Finding from another scan",
            message="Review the source pinout.",
        )

    stale_observed = named_peer_power_input_netlist()
    stale_scans = component_peer_pin_assignment_scans(stale_observed)
    stale_observed.nets["SYNTHETIC_RAIL_A"] = ()
    with pytest.raises(ValueError, match="does not match its current source netlist"):
        component_peer_candidates(stale_observed, peer_pin_scans=stale_scans)

    observed.nets["SYNTHETIC_RAIL_A"] = ()
    with pytest.raises(ValueError, match="stale against its source netlist"):
        project_component_power_input_open_evidence(candidate.source_evidence)


@pytest.mark.design_lint_rule(rule_id=NAMED_PEER_POWER_INPUT_OPEN_RULE_ID)
def test_common_named_peer_power_input_control_has_no_open_candidate() -> None:
    observed = named_peer_power_input_netlist(assignments=("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_A"))
    candidates = component_peer_candidates(
        observed,
        peer_pin_scans=component_peer_pin_assignment_scans(observed),
    )

    assert NAMED_PEER_POWER_INPUT_OPEN_RULE_ID not in {item.rule_id for item in candidates}
