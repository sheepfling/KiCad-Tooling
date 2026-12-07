"""Coordinate the deterministic connector return fixture themes."""

from __future__ import annotations

from pathlib import Path

from .ci_hosted_connector_return_context import (
    ConnectorReturnFixtureContext,
    ConnectorReturnLog,
    prepare_connector_return_fixture_context,
)
from .ci_hosted_connector_return_db9_returns import verify_db9_neutral_return_cases
from .ci_hosted_connector_return_footprint_peers import (
    verify_footprint_alias_peer_all_open,
    verify_footprint_alias_peer_assignments,
    verify_footprint_alias_peer_open_outlier,
)
from .ci_hosted_connector_return_grounding import (
    verify_connector_grounding_contracts,
    verify_db9_return_contracts,
)
from .ci_hosted_connector_return_mapped_returns import verify_mapped_return_interfaces
from .ci_hosted_connector_return_mapped_supplies import verify_mapped_supply_interfaces
from .ci_hosted_connector_return_mapped_supply_return import (
    verify_mapped_supply_return_sharing,
)
from .ci_hosted_connector_return_mapped_supply_signal import (
    verify_mapped_supply_signal_sharing,
)
from .ci_hosted_connector_return_named_passive_divergence import (
    verify_footprint_alias_named_passive_divergence,
)
from .ci_hosted_connector_return_named_passive_open import (
    verify_footprint_alias_named_passive_open,
)
from .ci_hosted_connector_return_named_power_input_all_open import (
    verify_footprint_alias_named_power_input_all_open,
)
from .ci_hosted_connector_return_named_power_input_divergence import (
    verify_footprint_alias_named_power_input_divergence,
)
from .ci_hosted_connector_return_named_power_output_all_open import (
    verify_footprint_alias_named_power_output_all_open,
)
from .ci_hosted_connector_return_named_power_output_divergence import (
    verify_footprint_alias_named_power_output_divergence,
)
from .ci_hosted_connector_return_named_signal_all_open import (
    verify_footprint_alias_named_signal_all_open,
)
from .ci_hosted_connector_return_named_signal_divergence import (
    verify_footprint_alias_named_signal_divergence,
)
from .ci_hosted_connector_return_named_signal_mode_dependent_open import (
    verify_footprint_alias_named_signal_mode_dependent_open,
)
from .ci_hosted_connector_return_offboard import verify_offboard_connector_interfaces
from .ci_hosted_connector_return_peer_metadata_divergence import (
    verify_footprint_alias_peer_metadata_divergence,
)
from .ci_hosted_connector_return_peer_missing_metadata_open import (
    verify_footprint_alias_peer_missing_metadata_open_outlier,
)
from .ci_hosted_connector_return_peer_outliers import verify_peer_pin_outlier_cases
from .ci_hosted_connector_return_peer_pins import verify_peer_pin_assignments
from .ci_hosted_connector_return_peer_power import verify_peer_power_inputs
from .ci_hosted_connector_return_peer_scope import verify_connector_peer_scope
from .ci_hosted_connector_return_power import verify_connector_power_inputs
from .ci_hosted_connector_return_receipts import emit_connector_return_receipts
from .ci_hosted_connector_return_returns import (
    verify_connector_return_distribution,
    verify_numbered_pwm_return_cases,
    verify_ret_return_label_cases,
)
from .ci_hosted_connector_return_signal_output import (
    verify_footprint_alias_named_signal_output,
)
from .ci_hosted_connector_return_supply import verify_positive_rail_return_cases


def connector_return_lint_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> None:
    """Run the themed synthetic connector-return fixture suite."""
    context = prepare_connector_return_fixture_context(root, project=project, image=image, log=log)
    db9_control_nets = verify_connector_return_distribution(context)
    verify_connector_power_inputs(context)
    verify_positive_rail_return_cases(context)
    verify_connector_grounding_contracts(context, db9_control_nets)
    verify_db9_neutral_return_cases(context)
    verify_peer_power_inputs(context)
    peer_pin_coverage_receipts = verify_peer_pin_assignments(context)
    peer_pin_coverage_receipts.update(verify_footprint_alias_peer_assignments(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_peer_open_outlier(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_signal_output(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_signal_divergence(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_power_input_divergence(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_power_input_all_open(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_power_output_all_open(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_signal_all_open(context))
    peer_pin_coverage_receipts.update(
        verify_footprint_alias_named_signal_mode_dependent_open(context)
    )
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_passive_open(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_passive_divergence(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_peer_metadata_divergence(context))
    peer_pin_coverage_receipts.update(
        verify_footprint_alias_peer_missing_metadata_open_outlier(context)
    )
    peer_pin_coverage_receipts.update(verify_footprint_alias_named_power_output_divergence(context))
    peer_pin_coverage_receipts.update(verify_footprint_alias_peer_all_open(context))
    verify_offboard_connector_interfaces(context)
    verify_peer_pin_outlier_cases(context)
    verify_mapped_return_interfaces(context)
    verify_mapped_supply_interfaces(context)
    verify_mapped_supply_signal_sharing(context)
    verify_mapped_supply_return_sharing(context)
    verify_connector_peer_scope(context)
    emit_connector_return_receipts(context, peer_pin_coverage_receipts)


def numbered_pwm_return_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> ConnectorReturnFixtureContext:
    """Run only the native numbered 0V PWM return fault/control cases."""
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=image,
        log=log,
        case_names=("four-db9-pwm-fault", "four-db9-pwm-control"),
    )
    verify_numbered_pwm_return_cases(context)
    emit_connector_return_receipts(context, {})
    return context


def ret_return_label_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> None:
    """Run only the native numbered, unindexed, and common return-label cases."""
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=image,
        log=log,
        case_names=(
            "cpu-numbered-fault",
            "cpu-numbered-control",
            "cpu-mixed-fault",
            "cpu-mixed-unlike-stem-control",
            "ret-numbered-fault",
            "rs-protocol-numbers-fault",
            "ret-unindexed-fault",
            "ret-control",
            "vss-control",
        ),
    )
    verify_ret_return_label_cases(context)
    emit_connector_return_receipts(context, {})


def db9_return_contract_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> ConnectorReturnFixtureContext:
    """Run only the synthetic DB9 common-versus-isolated return contract pair."""
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=image,
        log=log,
        case_names=("four-db9-fault", "four-db9-control"),
        erc_case_names=("four-db9-fault", "four-db9-control"),
        supported_versions=("10.0.0", "10.0.5", "10.0.8"),
    )
    fault = context.reports["four-db9-fault", "first"]
    control = context.reports["four-db9-control", "first"]
    expected_findings = {"connector.repeated_pin_function", "net.numbered_returns"}
    if fault.status != "REVIEW" or {item.rule_id for item in fault.findings} != expected_findings:
        raise ValueError("Split DB9 return fixture lost the expected deterministic review")
    if control.status != "PASS" or control.findings:
        raise ValueError("Common-return DB9 control no longer passes without findings")
    erc_error_counts: dict[str, int] = {}
    erc_warning_counts: dict[str, int] = {}
    for case in ("four-db9-fault", "four-db9-control"):
        erc = context.erc_reports[case, "first"]
        errors = tuple(
            item
            for item in erc.violations
            if item.severity.casefold() == "error" and not item.excluded
        )
        if errors:
            details = tuple(f"{item.type}: {item.description or ''}" for item in errors)
            raise ValueError(f"Native ERC reports {case} DB9 return fixture errors: {details}")
        erc_error_counts[case] = len(errors)
        erc_warning_counts[case] = sum(
            item.severity.casefold() == "warning" and not item.excluded for item in erc.violations
        )
    context.log.event(
        f"{context.stage_prefix}/native-erc",
        "PASS",
        kicad_version=context.config.kicad_version,
        fault_error_count=erc_error_counts["four-db9-fault"],
        control_error_count=erc_error_counts["four-db9-control"],
        fault_warning_count=erc_warning_counts["four-db9-fault"],
        control_warning_count=erc_warning_counts["four-db9-control"],
        fault_erc_sha256=context.erc_report_hashes["four-db9-fault", "first"],
        fault_repeat_erc_sha256=context.erc_report_hashes["four-db9-fault", "repeat"],
        fault_erc_receipt=(context.scratch / "output" / "four-db9-fault.first.erc.json")
        .relative_to(context.root)
        .as_posix(),
        fault_repeat_erc_receipt=(context.scratch / "output" / "four-db9-fault.repeat.erc.json")
        .relative_to(context.root)
        .as_posix(),
        control_erc_sha256=context.erc_report_hashes["four-db9-control", "first"],
        control_repeat_erc_sha256=context.erc_report_hashes["four-db9-control", "repeat"],
        control_erc_receipt=(context.scratch / "output" / "four-db9-control.first.erc.json")
        .relative_to(context.root)
        .as_posix(),
        control_repeat_erc_receipt=(context.scratch / "output" / "four-db9-control.repeat.erc.json")
        .relative_to(context.root)
        .as_posix(),
        repeatable="true",
    )
    db9_control_nets = context.observed_contracts["four-db9-control", "first"].nets
    verify_db9_return_contracts(context, db9_control_nets)
    emit_connector_return_receipts(context, {})
    return context


def connector_no_return_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> None:
    """Run a generic-pin connector fault and named-return native control."""
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=image,
        log=log,
        case_names=("four-db9-neutral-fault", "vss-control"),
    )
    fault = context.reports["four-db9-neutral-fault", "first"]
    no_return_findings = tuple(
        finding for finding in fault.findings if finding.rule_id == "connector.no_connected_return"
    )
    expected_subjects = {f"J{reference}: no connected return" for reference in range(1, 5)}
    fault_netlist = context.observed_contracts["four-db9-neutral-fault", "first"]
    if (
        fault.status != "REVIEW"
        or {finding.subject for finding in no_return_findings} != expected_subjects
        or fault_netlist.pin_functions.get("J1.7") != "7"
        or fault_netlist.pin_functions.get("J1.9") != "9"
    ):
        raise ValueError("Generic-pin connector fault lost exact no-return review evidence")

    control = context.reports["vss-control", "first"]
    control_netlist = context.observed_contracts["vss-control", "first"]
    expected_return_pins = {f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)}
    if (
        control.status != "PASS"
        or control.findings
        or set(control_netlist.nets.get("VSSA", ())) != expected_return_pins
        or any(control_netlist.pin_functions.get(pin) != "GND" for pin in expected_return_pins)
    ):
        raise ValueError("Named-return connector control no longer passes with exact pin coverage")
    emit_connector_return_receipts(context, {})
