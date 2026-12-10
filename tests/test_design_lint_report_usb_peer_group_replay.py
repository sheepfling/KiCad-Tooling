"""Replay USB peer finding families from the report's retained source routes."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_report_usb_peer_group_validation import (
    UsbPeerGroupReportValidationInput,
    validate_usb_peer_group_report_sources,
)
from kicad_tooling.hwrepo.design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from kicad_tooling.hwrepo.design_lint_usb_peer_data_crossing_candidate_evidence import (
    UsbPeerDataCrossingCandidate,
)
from kicad_tooling.hwrepo.design_lint_usb_peer_report_replay import (
    UsbPeerReportReplayInputs,
    replay_usb_peer_report_inputs,
)
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintPolicy,
    DesignLintReport,
)
from tests.design_lint_fixtures.usb_data_pair_crossing import usb_data_pair_crossing_netlist
from tests.design_lint_fixtures.usb_generic_connector_pair import (
    generic_usb_connector_pair_netlist,
)
from tests.usb_data_path_support import lint_report as usb_data_path_report
from tests.usb_data_path_support import usb_inline_component_netlist
from tests.usb_peer_reference_support import lint_report as usb_peer_report
from tests.usb_peer_reference_support import usb_peer_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def _crossing_report() -> DesignLintReport:
    observed = usb_data_pair_crossing_netlist()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-usb-peer-group-crossing",
        observed=observed,
        netlist_sha256="c" * 64,
    )
    return evaluate(coach.project_id, coach, DesignLintPolicy())


def _generic_connector_report() -> DesignLintReport:
    observed = generic_usb_connector_pair_netlist()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-usb-peer-group-generic-connector",
        observed=observed,
        netlist_sha256="d" * 64,
    )
    return evaluate(coach.project_id, coach, DesignLintPolicy())


def _unsupported_topology_report() -> DesignLintReport:
    return usb_data_path_report(usb_inline_component_netlist(), None)


def test_unmapped_topology_saved_report_retains_endpoint_reference_nets() -> None:
    report = _unsupported_topology_report()
    finding = next(
        item for item in report.findings if item.rule_id == "bus.usb_unmapped_multi_pin_topology"
    )

    assert finding.evidence["connector_reference_net"] == ("GND",)
    assert finding.evidence["PHY_reference_net"] == ("GND",)
    assert report.usb_peer_reference_coverage is not None
    candidate = report.usb_peer_reference_coverage.unsupported_multi_pin_paths[0]
    assert (candidate.connector_reference_net, candidate.phy_reference_net) == ("GND", "GND")


def _reject_omitted_finding(report: DesignLintReport, rule_id: str) -> None:
    original = tuple(item for item in report.findings if item.rule_id == rule_id)
    assert original
    inputs = UsbPeerGroupReportValidationInput(
        findings=tuple(item for item in report.findings if item.rule_id != rule_id),
        peer_coverage=report.usb_peer_reference_coverage,
        mapped_check_runs=report.mapped_check_runs,
        connector_coverage=report.connector_coverage,
        protocol_source_scan=report.protocol_candidate_source_scan,
        report_netlist_sha256=report.netlist_sha256,
        schema_version=report.schema_version,
        findings_complete=True,
    )

    with pytest.raises(
        ValueError,
        match="USB peer findings must match retained netlist, map, and connector scope",
    ):
        validate_usb_peer_group_report_sources(inputs)


@pytest.mark.parametrize(
    ("rule_id", "report_factory"),
    (
        pytest.param(
            "bus.usb_peer_reference_review",
            lambda: usb_peer_report(usb_peer_netlist()),
            id="reference-review",
            marks=pytest.mark.design_lint_rule(rule_id="bus.usb_peer_reference_review"),
        ),
        pytest.param(
            "bus.usb_peer_data_pair_crossed",
            _crossing_report,
            id="crossed-data-pair",
            marks=pytest.mark.design_lint_rule(rule_id="bus.usb_peer_data_pair_crossed"),
        ),
        pytest.param(
            "bus.usb_generic_connector_phy_pair_review",
            _generic_connector_report,
            id="generic-connector-pair",
            marks=pytest.mark.design_lint_rule(rule_id="bus.usb_generic_connector_phy_pair_review"),
        ),
        pytest.param(
            "bus.usb_unmapped_multi_pin_topology",
            _unsupported_topology_report,
            id="unsupported-multi-pin-topology",
            marks=pytest.mark.design_lint_rule(rule_id="bus.usb_unmapped_multi_pin_topology"),
        ),
    ),
)
def test_complete_usb_peer_reports_replay_and_reject_omitted_findings(
    rule_id: str,
    report_factory: Callable[[], DesignLintReport],
) -> None:
    report = report_factory()

    assert report.schema_version == "60"
    assert any(item.rule_id == rule_id for item in report.findings)
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
    _reject_omitted_finding(report, rule_id)


@pytest.mark.design_lint_rule(rule_id="bus.usb_generic_connector_phy_pair_review")
def test_canonical_peer_replay_uses_the_retained_reviewed_connector_scope() -> None:
    observed = usb_data_pair_crossing_netlist()
    replay_inputs = UsbPeerReportReplayInputs(
        observed_netlist=observed,
        netlist_sha256="e" * 64,
        usb_data_path=UsbDataPathCandidateInputs(authored_map=None),
        reviewed_connector_references=("J1",),
    )

    replay = replay_usb_peer_report_inputs(replay_inputs)
    candidate = next(
        item for item in replay.candidates if item.rule_id == "bus.usb_peer_data_pair_crossed"
    )

    assert isinstance(candidate, UsbPeerDataCrossingCandidate)
    assert candidate.source_evidence.declared_connector_references == ("J1",)
    unscoped = next(
        item
        for item in replay_usb_peer_report_inputs(
            UsbPeerReportReplayInputs(
                observed_netlist=observed,
                netlist_sha256="e" * 64,
                usb_data_path=UsbDataPathCandidateInputs(authored_map=None),
                reviewed_connector_references=(),
            )
        ).candidates
        if item.rule_id == "bus.usb_peer_data_pair_crossed"
    )
    assert isinstance(unscoped, UsbPeerDataCrossingCandidate)
    assert unscoped.source_evidence.declared_connector_references == ()
