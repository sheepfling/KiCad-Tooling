"""Source-bound connector peer-pin reports for hash-seed tests."""

from __future__ import annotations

from hashlib import sha256

from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_open_part_id_peer_netlist,
    generic_open_peer_netlist,
    generic_partial_open_part_id_peer_netlist,
    review_generic_peer_pin_policy,
)
from tests.design_lint_fixtures.isolated_review_policy import evaluate_isolated as evaluate
from tests.json_types import JsonObject


def generic_peer_all_open_report(*, open_pin_assignments: bool) -> JsonObject:
    """Serialize an all-open generic contact or its connected control."""
    observed = generic_open_peer_netlist(open_pin_assignments=open_pin_assignments)
    netlist_sha256 = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-peer-pin-all-open",
        coach(observed, netlist_sha256),
        review_generic_peer_pin_policy(),
    )
    return report.model_dump(mode="json")


def generic_power_input_peer_all_open_report(*, connect_targets: bool) -> JsonObject:
    """Serialize an opt-in generic power-input peer fault or common-net control."""
    observed = generic_open_part_id_peer_netlist(target_pin_type="power_in")
    if connect_targets:
        nets = dict(observed.nets)
        nets["+5V"] = (*nets["+5V"], *(f"J{index}.2" for index in range(1, 5)))
        observed = observed.model_copy(update={"nets": nets})
    netlist_sha256 = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-generic-power-input-peer-all-open",
        coach(observed, netlist_sha256),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.generic_peer_power_input_all_open",
                    mode="review",
                    reason="Hash-seed fixture opts into generic power-input peer review",
                ),
                DesignLintRuleOverride(
                    rule_id="connector.unconnected_power_input",
                    mode="off",
                    reason="Hash-seed fixture isolates the peer comparison",
                ),
            )
        ),
    )
    return report.model_dump(mode="json")


def generic_power_input_unanchored_peer_all_open_report(*, connect_targets: bool) -> JsonObject:
    """Serialize the unanchored generic power-input peer fault or control."""
    references = ("J1", "J2", "J3", "J4")
    observed = generic_open_part_id_peer_netlist(
        target_pin_type="power_in",
        anchor_nets=tuple(f"PORT_{reference}" for reference in references),
    )
    if connect_targets:
        nets = dict(observed.nets)
        nets["VBUS"] = tuple(f"{reference}.2" for reference in references)
        observed = observed.model_copy(update={"nets": nets})
    netlist_sha256 = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-generic-power-input-unanchored-peer-all-open",
        coach(observed, netlist_sha256),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.generic_peer_power_input_all_open_unanchored",
                    mode="review",
                    reason="Hash-seed fixture opts into unanchored peer review",
                ),
                DesignLintRuleOverride(
                    rule_id="connector.unconnected_power_input",
                    mode="off",
                    reason="Hash-seed fixture isolates the peer comparison",
                ),
            )
        ),
    )
    return report.model_dump(mode="json")


def generic_power_output_unanchored_peer_all_open_report(*, connect_targets: bool) -> JsonObject:
    """Serialize the unanchored generic power-output peer fault or control."""
    references = ("J1", "J2", "J3", "J4")
    observed = generic_open_part_id_peer_netlist(
        target_pin_type="power_out",
        anchor_nets=tuple(f"PORT_{reference}" for reference in references),
    )
    if connect_targets:
        nets = dict(observed.nets)
        nets["VBUS"] = tuple(f"{reference}.2" for reference in references)
        observed = observed.model_copy(update={"nets": nets})
    netlist_sha256 = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-generic-power-output-unanchored-peer-all-open",
        coach(observed, netlist_sha256),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.generic_peer_power_output_all_open_unanchored",
                    mode="review",
                    reason="Hash-seed fixture opts into unanchored peer review",
                ),
                DesignLintRuleOverride(
                    rule_id="connector.unconnected_power_output",
                    mode="off",
                    reason="Hash-seed fixture isolates the peer comparison",
                ),
            )
        ),
    )
    return report.model_dump(mode="json")


def generic_power_output_peer_all_open_report(*, connect_targets: bool) -> JsonObject:
    """Serialize an opt-in generic power-output peer fault or common-net control."""
    observed = generic_open_part_id_peer_netlist(target_pin_type="power_out")
    if connect_targets:
        nets = dict(observed.nets)
        nets["VBUS"] = tuple(f"J{index}.2" for index in range(1, 5))
        observed = observed.model_copy(update={"nets": nets})
    netlist_sha256 = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-generic-power-output-peer-all-open",
        coach(observed, netlist_sha256),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.generic_peer_power_output_all_open",
                    mode="review",
                    reason="Hash-seed fixture opts into generic power-output peer review",
                ),
                DesignLintRuleOverride(
                    rule_id="connector.unconnected_power_output",
                    mode="off",
                    reason="Hash-seed fixture isolates the peer comparison",
                ),
            )
        ),
    )
    return report.model_dump(mode="json")


def generic_power_input_peer_open_outlier_report(*, connect_all_targets: bool) -> JsonObject:
    """Serialize a partially open generic power-input peer fault or control."""
    assigned_references = ("J1", "J2", "J3", "J4") if connect_all_targets else ("J1", "J2", "J3")
    observed = generic_partial_open_part_id_peer_netlist(
        assigned_references=assigned_references,
    )
    netlist_sha256 = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-generic-power-input-open-outlier",
        coach(observed, netlist_sha256),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.generic_peer_power_input_open_outlier",
                    mode="review",
                    reason="Hash-seed fixture opts into generic peer open-outlier review",
                ),
                DesignLintRuleOverride(
                    rule_id="connector.unconnected_power_input",
                    mode="off",
                    reason="Hash-seed fixture isolates the grouped peer cue",
                ),
            )
        ),
    )
    return report.model_dump(mode="json")


def generic_power_output_peer_open_outlier_report(*, connect_all_targets: bool) -> JsonObject:
    """Serialize a partially open generic power-output peer fault or control."""
    assigned_references = ("J1", "J2", "J3", "J4") if connect_all_targets else ("J1", "J2", "J3")
    observed = generic_partial_open_part_id_peer_netlist(
        assigned_references=assigned_references,
        target_pin_type="power_out",
    )
    netlist_sha256 = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-generic-power-output-open-outlier",
        coach(observed, netlist_sha256),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.generic_peer_power_output_open_outlier",
                    mode="review",
                    reason="Hash-seed fixture opts into generic power-output peer review",
                ),
                DesignLintRuleOverride(
                    rule_id="connector.unconnected_power_output",
                    mode="off",
                    reason="Hash-seed fixture isolates the grouped peer cue",
                ),
            )
        ),
    )
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    """Return generic peer-pin fault and control reports."""
    return {
        "connector_generic_peer_pin_all_open_fault": generic_peer_all_open_report(
            open_pin_assignments=True,
        ),
        "connector_generic_peer_pin_all_open_control": generic_peer_all_open_report(
            open_pin_assignments=False,
        ),
        "connector_generic_power_input_all_open_fault": generic_power_input_peer_all_open_report(
            connect_targets=False,
        ),
        "connector_generic_power_input_all_open_control": generic_power_input_peer_all_open_report(
            connect_targets=True,
        ),
        "connector_generic_power_input_all_open_unanchored_fault": (
            generic_power_input_unanchored_peer_all_open_report(connect_targets=False)
        ),
        "connector_generic_power_input_all_open_unanchored_control": (
            generic_power_input_unanchored_peer_all_open_report(connect_targets=True)
        ),
        "connector_generic_power_output_all_open_unanchored_fault": (
            generic_power_output_unanchored_peer_all_open_report(connect_targets=False)
        ),
        "connector_generic_power_output_all_open_unanchored_control": (
            generic_power_output_unanchored_peer_all_open_report(connect_targets=True)
        ),
        "connector_generic_power_output_all_open_fault": generic_power_output_peer_all_open_report(
            connect_targets=False,
        ),
        "connector_generic_power_output_all_open_control": generic_power_output_peer_all_open_report(
            connect_targets=True,
        ),
        "connector_generic_power_input_open_outlier_fault": generic_power_input_peer_open_outlier_report(
            connect_all_targets=False,
        ),
        "connector_generic_power_input_open_outlier_control": generic_power_input_peer_open_outlier_report(
            connect_all_targets=True,
        ),
        "connector_generic_power_output_open_outlier_fault": generic_power_output_peer_open_outlier_report(
            connect_all_targets=False,
        ),
        "connector_generic_power_output_open_outlier_control": generic_power_output_peer_open_outlier_report(
            connect_all_targets=True,
        ),
    }
