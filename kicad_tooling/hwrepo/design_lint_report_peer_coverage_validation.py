from __future__ import annotations

from dataclasses import dataclass

from .can_peer_reference_models import CanPeerReferenceCoverageReport
from .component_peer_pin_models import (
    UNCONNECTED_PEER_PIN_RULE_IDS,
    ComponentPeerPinRuleCoverage,
)
from .component_peer_pin_report_candidates import (
    generic_peer_candidate_from_source,
    generic_power_input_divergence_candidate_from_source,
    unconnected_peer_pin_candidate_from_source,
)
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_can_peer_reference_validation import (
    validate_can_peer_reference_findings,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_component_named_power_input_validation import (
    ComponentNamedPowerInputValidationInput,
    validate_component_named_power_input_sources,
)
from .design_lint_report_component_peer_open_validation import (
    ComponentPeerOpenValidationInput,
    validate_component_peer_open_sources,
)
from .design_lint_report_i2c_peer_reference_validation import (
    validate_i2c_peer_reference_findings,
)
from .design_lint_report_rs485_peer_reference_validation import (
    validate_rs485_peer_reference_findings,
)
from .design_lint_report_serial_peer_reference_validation import (
    validate_serial_peer_reference_findings,
)
from .design_lint_report_spi_peer_reference_validation import (
    validate_spi_peer_reference_findings,
)
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .design_lint_report_usb_peer_reference_validation import (
    validate_usb_peer_reference_findings,
)
from .i2c_peer_reference_models import I2cPeerReferenceCoverageReport
from .model_primitives import Digest
from .rs485_peer_reference_models import Rs485PeerReferenceCoverageReport
from .serial_peer_reference_models import SerialPeerReferenceCoverageReport
from .spi_peer_reference_models import SpiPeerReferenceCoverageReport
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport


@dataclass(frozen=True, slots=True)
class PeerCoverageReportContext:
    """Report source identity and finding completeness for peer reconciliation."""

    netlist_sha256: Digest | None
    findings: tuple[DesignLintFinding, ...]
    findings_complete: bool


@dataclass(frozen=True, slots=True)
class PeerRuleCoverageEvidence:
    """Coverage records for the component-peer rule family."""

    component_peer_pin: tuple[ComponentPeerPinRuleCoverage, ...]


@dataclass(frozen=True, slots=True)
class ProtocolPeerReferenceEvidence:
    """Protocol-specific reference coverage retained under each protocol owner."""

    usb: UsbPeerReferenceCoverageReport | None
    serial: SerialPeerReferenceCoverageReport | None
    i2c: I2cPeerReferenceCoverageReport | None
    spi: SpiPeerReferenceCoverageReport | None
    can: CanPeerReferenceCoverageReport | None
    rs485: Rs485PeerReferenceCoverageReport | None


@dataclass(frozen=True, slots=True)
class PeerCoverageValidationInput:
    """Typed report context and coverage families entering peer validation."""

    report_context: PeerCoverageReportContext
    rule_coverage: PeerRuleCoverageEvidence
    protocol_references: ProtocolPeerReferenceEvidence
    require_usb_candidate_sources: bool
    require_serial_candidate_sources: bool
    require_i2c_candidate_sources: bool
    require_spi_candidate_sources: bool
    require_can_candidate_sources: bool
    require_rs485_candidate_sources: bool
    component_peer_pin_source_schema_version: ReportSchemaVersion
    require_component_assignment_outlier_sources: bool = False
    require_component_power_input_divergence_sources: bool = False
    require_component_unconnected_sources: bool = False


def validate_peer_coverage(inputs: PeerCoverageValidationInput) -> None:
    """Reconcile typed peer coverage against this report's netlist and findings."""
    report_context = inputs.report_context
    netlist_sha256 = report_context.netlist_sha256
    findings = report_context.findings
    findings_complete = report_context.findings_complete
    component_peer_pin_coverage = inputs.rule_coverage.component_peer_pin
    usb_peer_reference_coverage = inputs.protocol_references.usb
    serial_peer_reference_coverage = inputs.protocol_references.serial
    i2c_peer_reference_coverage = inputs.protocol_references.i2c
    spi_peer_reference_coverage = inputs.protocol_references.spi
    can_peer_reference_coverage = inputs.protocol_references.can
    rs485_peer_reference_coverage = inputs.protocol_references.rs485

    component_peer_pin_rule_ids = [item.rule_id for item in component_peer_pin_coverage]
    if len(component_peer_pin_rule_ids) != len(set(component_peer_pin_rule_ids)):
        raise ValueError("Component peer-pin coverage entries must use unique rule IDs")
    expected_component_peer_pin_rule_ids = {
        "component.peer_power_output_unconnected",
        "component.peer_signal_output_unconnected",
        "component.peer_signal_input_unconnected",
        "component.peer_bidirectional_pin_unconnected",
        "component.peer_power_input_assignment_divergence",
        "component.peer_power_input_named_assignment_divergence",
        "component.peer_power_input_named_all_open",
        "component.peer_power_input_open_assignment",
        "component.generic_peer_pin_assignment_outlier",
        "component.generic_peer_pin_mixed_open",
        "component.generic_peer_pin_all_open",
    }
    if component_peer_pin_rule_ids and set(component_peer_pin_rule_ids) != (
        expected_component_peer_pin_rule_ids
    ):
        raise ValueError("Component peer-pin coverage must include every supported rule")
    unconnected_findings = any(
        finding.rule_id in UNCONNECTED_PEER_PIN_RULE_IDS for finding in findings
    )
    if (
        inputs.require_component_unconnected_sources
        and findings_complete
        and (netlist_sha256 is not None or unconnected_findings)
    ):
        missing_coverage = UNCONNECTED_PEER_PIN_RULE_IDS - set(component_peer_pin_rule_ids)
        if missing_coverage:
            raise ValueError("Design-lint schema v38 requires component unconnected-peer coverage")
    for item in component_peer_pin_coverage:
        if item.netlist_sha256 != netlist_sha256:
            raise ValueError("Component peer-pin coverage must use this report's netlist")
        expected_findings = sum(finding.rule_id == item.rule_id for finding in findings)
        if findings_complete and item.finding_count != expected_findings:
            raise ValueError("Component peer-pin findings must match report findings")
        if item.rule_id in UNCONNECTED_PEER_PIN_RULE_IDS:
            sources = item.unconnected_pin_sources
            if inputs.require_component_unconnected_sources and sources is None:
                raise ValueError(
                    "Design-lint schema v38 requires component unconnected-peer source rows"
                )
            if sources is not None and findings_complete:
                validate_report_candidate_projection(
                    findings,
                    tuple(unconnected_peer_pin_candidate_from_source(source) for source in sources),
                    {item.rule_id},
                    "Component unconnected-peer findings must match retained source rows",
                )
    assignment_outlier_rule_id = "component.generic_peer_pin_assignment_outlier"
    assignment_outlier_coverage = next(
        (
            item
            for item in component_peer_pin_coverage
            if item.rule_id == assignment_outlier_rule_id
        ),
        None,
    )
    assignment_outlier_findings = tuple(
        finding for finding in findings if finding.rule_id == assignment_outlier_rule_id
    )
    if assignment_outlier_coverage is None:
        if inputs.require_component_assignment_outlier_sources and assignment_outlier_findings:
            raise ValueError(
                "Design-lint schema v26 requires generic component-peer assignment sources"
            )
    else:
        assignment_sources = assignment_outlier_coverage.generic_peer_pin_assignment_outlier_sources
        if inputs.require_component_assignment_outlier_sources and assignment_sources is None:
            raise ValueError(
                "Design-lint schema v26 requires generic component-peer assignment sources"
            )
        if assignment_sources is not None and findings_complete:
            validate_report_candidate_projection(
                findings,
                tuple(generic_peer_candidate_from_source(item) for item in assignment_sources),
                {assignment_outlier_rule_id},
                "Generic component-peer assignment findings must match retained source rows",
            )
    power_input_rule_id = "component.peer_power_input_assignment_divergence"
    power_input_coverage = next(
        (item for item in component_peer_pin_coverage if item.rule_id == power_input_rule_id),
        None,
    )
    power_input_findings = tuple(
        finding for finding in findings if finding.rule_id == power_input_rule_id
    )
    if power_input_coverage is None:
        if inputs.require_component_power_input_divergence_sources and power_input_findings:
            raise ValueError(
                "Design-lint schema v32 requires generic power-input divergence sources"
            )
    else:
        power_input_sources = power_input_coverage.power_input_assignment_divergence_sources
        if inputs.require_component_power_input_divergence_sources and power_input_sources is None:
            raise ValueError(
                "Design-lint schema v32 requires generic power-input divergence sources"
            )
        if power_input_sources is not None and findings_complete:
            validate_report_candidate_projection(
                findings,
                tuple(
                    generic_power_input_divergence_candidate_from_source(item)
                    for item in power_input_sources
                ),
                {power_input_rule_id},
                "Generic power-input divergence findings must match retained source rows",
            )
    validate_component_named_power_input_sources(
        ComponentNamedPowerInputValidationInput(
            coverage=component_peer_pin_coverage,
            findings=findings,
            report_netlist_sha256=netlist_sha256,
            findings_complete=findings_complete,
            require_source_rows=report_schema_is_at_least(
                inputs.component_peer_pin_source_schema_version, 49
            ),
        )
    )
    validate_component_peer_open_sources(
        ComponentPeerOpenValidationInput(
            coverage=component_peer_pin_coverage,
            findings=findings,
            report_netlist_sha256=netlist_sha256,
            findings_complete=findings_complete,
            require_source_rows=report_schema_is_at_least(
                inputs.component_peer_pin_source_schema_version, 51
            ),
        )
    )
    if usb_peer_reference_coverage is not None:
        item = usb_peer_reference_coverage
        if item.netlist_sha256 != netlist_sha256:
            raise ValueError("USB peer-reference coverage must use this report's netlist")
    validate_usb_peer_reference_findings(
        usb_peer_reference_coverage,
        findings,
        netlist_sha256,
        complete=findings_complete,
        require_source_rows=inputs.require_usb_candidate_sources,
    )
    validate_serial_peer_reference_findings(
        serial_peer_reference_coverage,
        findings,
        netlist_sha256,
        complete=findings_complete,
        require_source_rows=inputs.require_serial_candidate_sources,
    )
    validate_i2c_peer_reference_findings(
        i2c_peer_reference_coverage,
        findings,
        netlist_sha256,
        complete=findings_complete,
        require_source_rows=inputs.require_i2c_candidate_sources,
    )
    validate_spi_peer_reference_findings(
        spi_peer_reference_coverage,
        findings,
        netlist_sha256,
        complete=findings_complete,
        require_source_rows=inputs.require_spi_candidate_sources,
    )
    validate_can_peer_reference_findings(
        can_peer_reference_coverage,
        findings,
        netlist_sha256,
        complete=findings_complete,
        require_source_rows=inputs.require_can_candidate_sources,
    )
    validate_rs485_peer_reference_findings(
        rs485_peer_reference_coverage,
        findings,
        netlist_sha256,
        complete=findings_complete,
        require_source_rows=inputs.require_rs485_candidate_sources,
    )
