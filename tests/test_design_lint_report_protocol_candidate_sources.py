"""Retain and replay source inputs for saved I3C, Ethernet, and USB findings."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_protocol_candidate_validation import (
    validate_protocol_candidate_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
)
from tests.design_lint_fixtures import coach, complementary_usb_netlist
from tests.design_lint_fixtures.ethernet_data_labels import ethernet_data_label_netlist
from tests.design_lint_fixtures.ethernet_data_unconnected import ethernet_data_unconnected_netlist
from tests.design_lint_fixtures.ethernet_generic_connector_pair import (
    generic_ethernet_connector_pair_netlist,
)
from tests.design_lint_fixtures.ethernet_management_labels import ethernet_management_netlist
from tests.design_lint_fixtures.ethernet_signal_named_rail import (
    ethernet_signal_on_named_rail_netlist,
)
from tests.design_lint_fixtures.i3c_generic_connector_pair import (
    generic_i3c_connector_pair_netlist,
)
from tests.design_lint_fixtures.i3c_same_net import (
    i3c_distinct_lines_netlist,
    i3c_same_net_netlist,
)
from tests.design_lint_fixtures.i3c_signal_named_rail import i3c_signal_named_rail_netlist
from tests.design_lint_fixtures.usb_data_same_net import usb_data_same_net_netlist
from tests.design_lint_fixtures.usb_signal_named_rail import usb_signal_on_named_rail_netlist
from tests.design_lint_fixtures.usb_unconnected_data import usb_unconnected_data_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

_NETLIST_SHA256 = "a" * 64
_REPO_ROOT = Path(__file__).resolve().parents[1]
_PROTOCOL_REPORT_MODULES = (
    "kicad_tooling/hwrepo/protocol_candidate_report_source_models.py",
    "kicad_tooling/hwrepo/netlist_candidate_report_source_models.py",
    "kicad_tooling/hwrepo/design_lint_protocol_report_sources.py",
    "kicad_tooling/hwrepo/design_lint_report_protocol_candidate_validation.py",
    "kicad_tooling/hwrepo/design_lint_ethernet_inputs.py",
    "kicad_tooling/hwrepo/design_lint_bus_named_rail_candidates.py",
    "kicad_tooling/hwrepo/design_lint_usb_netlist_candidates.py",
    "kicad_tooling/hwrepo/design_lint_interfaces_usb_data_polarity.py",
    "kicad_tooling/hwrepo/usb_data_same_net.py",
    "kicad_tooling/hwrepo/usb_unconnected_data.py",
    "kicad_tooling/hwrepo/bus_usb_signal_named_rail.py",
)


def _report(netlist):
    return evaluate(
        "synthetic-protocol-report-source",
        coach(netlist, _NETLIST_SHA256, project_id="synthetic-protocol-report-source"),
        DesignLintPolicy(),
    )


@pytest.mark.parametrize(
    ("netlist", "rule_id"),
    [
        pytest.param(
            generic_i3c_connector_pair_netlist(),
            "bus.i3c_generic_connector_pair_review",
            marks=pytest.mark.design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review"),
        ),
        pytest.param(
            i3c_same_net_netlist(),
            "bus.i3c_sda_scl_same_net",
            marks=pytest.mark.design_lint_rule(rule_id="bus.i3c_sda_scl_same_net"),
        ),
        pytest.param(
            i3c_signal_named_rail_netlist(),
            "bus.i3c_signal_on_named_rail",
            marks=pytest.mark.design_lint_rule(rule_id="bus.i3c_signal_on_named_rail"),
        ),
        pytest.param(
            i3c_same_net_netlist().model_copy(update={"nets": {"I3C_SCL": ("U1.2",)}}),
            "bus.i3c_unconnected_pin",
            marks=pytest.mark.design_lint_rule(rule_id="bus.i3c_unconnected_pin"),
        ),
        pytest.param(
            ethernet_data_label_netlist(
                ("TDP", "TDN", "RDP", "RDN"),
                ("ETH_RX_P", "ETH_RX_N", "ETH_TX_P", "ETH_TX_N"),
            ),
            "bus.ethernet_data_label_mismatch",
            marks=pytest.mark.design_lint_rule(rule_id="bus.ethernet_data_label_mismatch"),
        ),
        pytest.param(
            generic_ethernet_connector_pair_netlist(),
            "bus.ethernet_generic_connector_pair_review",
            marks=pytest.mark.design_lint_rule(
                rule_id="bus.ethernet_generic_connector_pair_review"
            ),
        ),
        pytest.param(
            ethernet_management_netlist(labels=("ETH_MDIO", "ETH_MDC")),
            "bus.ethernet_management_label_mismatch",
            marks=pytest.mark.design_lint_rule(rule_id="bus.ethernet_management_label_mismatch"),
        ),
        pytest.param(
            ethernet_management_netlist(open_functions=("MDC",)),
            "bus.ethernet_management_unconnected_pin",
            marks=pytest.mark.design_lint_rule(rule_id="bus.ethernet_management_unconnected_pin"),
        ),
        pytest.param(
            ethernet_data_unconnected_netlist(open_pins=("U1.1",)),
            "bus.ethernet_data_unconnected_pin",
            marks=pytest.mark.design_lint_rule(rule_id="bus.ethernet_data_unconnected_pin"),
        ),
        pytest.param(
            ethernet_management_netlist(labels=("GND", "ETH_MDIO")),
            "bus.ethernet_management_signal_on_named_rail",
            marks=pytest.mark.design_lint_rule(
                rule_id="bus.ethernet_management_signal_on_named_rail"
            ),
        ),
        pytest.param(
            ethernet_signal_on_named_rail_netlist(),
            "bus.ethernet_signal_on_named_rail",
            marks=pytest.mark.design_lint_rule(rule_id="bus.ethernet_signal_on_named_rail"),
        ),
        pytest.param(
            usb_signal_on_named_rail_netlist(),
            "bus.usb_signal_on_named_rail",
            marks=pytest.mark.design_lint_rule(rule_id="bus.usb_signal_on_named_rail"),
        ),
        pytest.param(
            complementary_usb_netlist(positive_net="USB_DM", negative_net="USB_DP"),
            "bus.usb_data_polarity_label_mismatch",
            marks=pytest.mark.design_lint_rule(rule_id="bus.usb_data_polarity_label_mismatch"),
        ),
        pytest.param(
            usb_data_same_net_netlist(),
            "bus.usb_dp_dm_same_net",
            marks=pytest.mark.design_lint_rule(rule_id="bus.usb_dp_dm_same_net"),
        ),
        pytest.param(
            usb_unconnected_data_netlist(),
            "bus.usb_unconnected_data_pin",
            marks=pytest.mark.design_lint_rule(rule_id="bus.usb_unconnected_data_pin"),
        ),
    ],
)
def test_schema58_replays_i3c_ethernet_and_usb_netlist_candidates(netlist, rule_id: str) -> None:
    report = _report(netlist)

    assert report.schema_version == CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION == "60"
    assert any(finding.rule_id == rule_id for finding in report.findings)
    assert report.protocol_candidate_source_scan is not None
    assert report.protocol_candidate_source_scan.observed_netlist == netlist
    assert report.protocol_candidate_source_scan.netlist_sha256 == report.netlist_sha256
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_schema58_rejects_a_source_edit_that_changes_i3c_candidates() -> None:
    payload = json.loads(_report(generic_i3c_connector_pair_netlist()).model_dump_json())
    payload["protocol_candidate_source_scan"]["observed_netlist"]["nets"]["DATA_A"] = ["J1.1"]

    with pytest.raises(ValueError, match="Protocol findings must match retained source inputs"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema58_requires_source_rows_when_protocol_findings_exist() -> None:
    payload = json.loads(_report(generic_i3c_connector_pair_netlist()).model_dump_json())
    payload.pop("protocol_candidate_source_scan")

    with pytest.raises(ValueError, match="schema v58 requires protocol candidate source rows"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema58_rejects_a_source_edit_that_changes_ethernet_candidates() -> None:
    payload = json.loads(_report(ethernet_signal_on_named_rail_netlist()).model_dump_json())
    nets = payload["protocol_candidate_source_scan"]["observed_netlist"]["nets"]
    del nets["GND"]
    nets["SIGNAL_A"] = ["U1.1"]

    with pytest.raises(ValueError, match="Protocol findings must match retained source inputs"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema58_rejects_a_source_edit_that_changes_usb_named_rail_candidates() -> None:
    payload = json.loads(_report(usb_signal_on_named_rail_netlist()).model_dump_json())
    nets = payload["protocol_candidate_source_scan"]["observed_netlist"]["nets"]
    del nets["GND"]
    nets["USB_DP_NET"] = ["U1.1"]

    with pytest.raises(ValueError, match="Protocol findings must match retained source inputs"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema58_rejects_a_source_edit_that_changes_usb_data_candidates() -> None:
    payload = json.loads(_report(usb_data_same_net_netlist()).model_dump_json())
    payload["protocol_candidate_source_scan"]["observed_netlist"]["nets"]["USB_SHARED"] = ["U1.1"]

    with pytest.raises(ValueError, match="Protocol findings must match retained source inputs"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema58_retains_an_empty_scan_for_a_configured_netlist() -> None:
    report = _report(i3c_distinct_lines_netlist())

    assert not any(finding.rule_id.startswith("bus.i3c_") for finding in report.findings)
    assert report.protocol_candidate_source_scan is not None
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_schema56_remains_readable_without_i3c_source_rows() -> None:
    payload = json.loads(_report(generic_i3c_connector_pair_netlist()).model_dump_json())
    payload["schema_version"] = "56"
    payload.pop("protocol_candidate_source_scan", None)

    restored = DesignLintReport.model_validate_json(json.dumps(payload))

    assert restored.schema_version == "56"
    assert any(
        finding.rule_id == "bus.i3c_generic_connector_pair_review" for finding in restored.findings
    )


def test_schema57_reads_the_legacy_i3c_source_field_and_replays_i3c() -> None:
    payload = json.loads(_report(generic_i3c_connector_pair_netlist()).model_dump_json())
    payload["schema_version"] = "57"
    payload["i3c_candidate_source_scan"] = payload.pop("protocol_candidate_source_scan")

    restored = DesignLintReport.model_validate_json(json.dumps(payload))

    assert restored.schema_version == "57"
    assert restored.protocol_candidate_source_scan is not None
    assert any(
        finding.rule_id == "bus.i3c_generic_connector_pair_review" for finding in restored.findings
    )


def test_schema57_ethernet_findings_remain_readable_without_protocol_replay() -> None:
    payload = json.loads(_report(ethernet_signal_on_named_rail_netlist()).model_dump_json())
    payload["schema_version"] = "57"
    payload["i3c_candidate_source_scan"] = payload.pop("protocol_candidate_source_scan")

    restored = DesignLintReport.model_validate_json(json.dumps(payload))

    assert restored.schema_version == "57"
    assert restored.protocol_candidate_source_scan is not None
    assert any(
        finding.rule_id == "bus.ethernet_signal_on_named_rail" for finding in restored.findings
    )


def test_schema57_usb_named_rail_findings_remain_readable_without_protocol_replay() -> None:
    payload = json.loads(_report(usb_signal_on_named_rail_netlist()).model_dump_json())
    payload["schema_version"] = "57"
    payload["i3c_candidate_source_scan"] = payload.pop("protocol_candidate_source_scan")

    restored = DesignLintReport.model_validate_json(json.dumps(payload))

    assert restored.schema_version == "57"
    assert restored.protocol_candidate_source_scan is not None
    assert any(finding.rule_id == "bus.usb_signal_on_named_rail" for finding in restored.findings)


def test_incomplete_blocked_report_may_omit_a_protocol_source_scan() -> None:
    validate_protocol_candidate_report_sources(
        findings=(),
        source_scan=None,
        connector_coverage=None,
        report_netlist_sha256=_NETLIST_SHA256,
        schema_version="57",
        findings_complete=False,
    )


def test_connector_review_references_have_one_shared_projection() -> None:
    coverage = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Synthetic connector scope",
        entries=(
            ConnectorCoverageEntry(reference="J1", status="COVERED", interface_id="i3c"),
            ConnectorCoverageEntry(reference="J2", status="INCOMPLETE"),
        ),
    )

    assert coverage.reviewed_connector_references == ("J1",)


def test_protocol_report_modules_stay_focused_and_reuse_live_coordinators() -> None:
    for relative_path in _PROTOCOL_REPORT_MODULES:
        assert len((_REPO_ROOT / relative_path).read_text(encoding="utf-8").splitlines()) < 500

    source = ast.parse(
        (_REPO_ROOT / "kicad_tooling/hwrepo/design_lint_protocol_report_sources.py").read_text(
            encoding="utf-8"
        )
    )
    imports = {
        (node.level, node.module, alias.name)
        for node in ast.walk(source)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert (1, "design_lint_two_wire_signal_candidates", "two_wire_signal_candidates") in imports
    assert (1, "design_lint_bus_named_rail_candidates", "bus_named_rail_candidates") in imports
    assert (1, "design_lint_ethernet_candidates", "ethernet_candidates") in imports
    assert (1, "design_lint_ethernet_inputs", "EthernetCandidateInputs") in imports
    assert (1, "design_lint_usb_netlist_candidates", "usb_netlist_candidates") in imports
    assert not any(
        level == 1
        and module
        in {
            "i3c_same_net",
            "i3c_signal_named_rail",
            "i3c_unconnected_pins",
            "bus_ethernet_pair_labels",
            "bus_ethernet_unconnected_data",
            "bus_ethernet_unconnected_management",
            "bus_usb_signal_named_rail",
            "design_lint_interfaces_usb_data_polarity",
            "usb_data_same_net",
            "usb_unconnected_data",
        }
        for level, module, _ in imports
    )
