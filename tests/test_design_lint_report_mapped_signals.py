"""Retained mapped signal evidence must match the current contact map."""

import pytest

from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_report_mapped_signals import validate_mapped_signal_findings
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


@pytest.mark.parametrize("split", (False, True))
def test_retained_signal_evidence_rejects_tampering(split: bool) -> None:
    source = signal_sharing_netlist(second_net="OTHER" if split else "SHARED_SIGNAL_NET")
    coverage = signal_sharing_coverage(source, signal_names=("DATA", "data" if split else "CLOCK"))
    report, _ = signal_sharing_report(source, coverage=coverage)
    rule = "connector.mapped_signals_split_nets" if split else "connector.mapped_signals_share_net"
    finding = next(item for item in report.findings if item.rule_id == rule)
    snapshot = capture_connectivity_snapshot(
        "synthetic", source, {"synthetic.kicad_sch": "b" * 64}, "a" * 64, "10.0.5", "synthetic"
    )
    validate_mapped_signal_findings(coverage, snapshot, (finding,))
    for key, value in (
        ("component_reference", ("J2",)),
        ("component_pin", ("J1.1", "J1.1")),
        ("interface_signal", ("FORGED",)),
        ("assigned_nets", ("OTHER_NET",)),
        ("interface_role", ("return",)),
        ("interface_catalog_sha256", ("a" * 64,)),
    ):
        forged = finding.model_copy(update={"evidence": {**finding.evidence, key: value}})
        with pytest.raises(ValueError, match="Mapped signal"):
            validate_mapped_signal_findings(coverage, snapshot, (forged,))
    state = snapshot.pin_states["J1.1"].model_copy(update={"net": "OTHER", "peers": ()})
    changed = snapshot.model_copy(update={"pin_states": {**snapshot.pin_states, "J1.1": state}})
    with pytest.raises(ValueError, match="native connectivity"):
        validate_mapped_signal_findings(coverage, changed, (finding,))
    with pytest.raises(ValueError, match="unique"):
        validate_mapped_signal_findings(coverage, snapshot, (finding, finding))
    with pytest.raises(ValueError, match="complete catalog"):
        validate_mapped_signal_findings(None, snapshot, (finding,))
    with pytest.raises(ValueError, match="fingerprint"):
        validate_mapped_signal_findings(
            coverage, snapshot, (finding.model_copy(update={"fingerprint": "0" * 64}),)
        )

    entries = tuple(
        entry.model_copy(
            update={
                "mapped_pins": tuple(
                    pin.model_copy(update={"electrical_type": "no_connect"})
                    if pin.component_pin == "J1.1"
                    else pin
                    for pin in entry.mapped_pins
                )
            }
        )
        for entry in coverage.entries
    )
    contradictory = coverage.model_copy(update={"entries": entries})
    with pytest.raises(ValueError, match="retained signal contacts"):
        validate_mapped_signal_findings(contradictory, snapshot, (finding,))
