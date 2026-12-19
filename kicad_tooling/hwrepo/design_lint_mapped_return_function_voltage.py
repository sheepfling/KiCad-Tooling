"""Bind mapped connector voltage-label comparisons to current source evidence."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .connector_coverage_models import ConnectorCoverageReport
from .connector_mapped_return_function_voltage import (
    MappedReturnFunctionVoltageMismatch,
    mapped_return_function_voltage_mismatches,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "connector.mapped_return_function_voltage_mismatch"


def project_mapped_return_function_voltage(
    source: MappedReturnFunctionVoltageMismatch, coverage: ConnectorCoverageReport
) -> CandidateEvidenceProjection:
    contact = source.contact
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "component_pin": (contact.component_pin,),
            "interface_signal": (contact.interface_signal,),
            "reviewed_voltage_domain": (str(contact.voltage_domain),),
            "assigned_net": contact.nets,
            "domain_label_volts": ("0",),
            "function_label_volts": (str(source.function_voltage),),
            "native_function": (str(contact.symbol_function),),
            "interface_catalog_sha256": (str(coverage.interface_catalog_sha256),),
        },
    )


@dataclass(frozen=True, slots=True)
class MappedReturnFunctionVoltageScan:
    observed: NetlistContract
    coverage: ConnectorCoverageReport
    findings: tuple[MappedReturnFunctionVoltageMismatch, ...] = field(init=False)

    by_pin: Mapping[str, MappedReturnFunctionVoltageMismatch] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        coverage = self.coverage.model_copy(deep=True)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "coverage", coverage)
        findings = mapped_return_function_voltage_mismatches(observed, coverage)

        object.__setattr__(self, "findings", findings)
        object.__setattr__(
            self,
            "by_pin",
            MappingProxyType({item.contact.component_pin: item for item in findings}),
        )


@dataclass(frozen=True, slots=True)
class MappedReturnFunctionVoltageCandidate(Candidate):
    scan: MappedReturnFunctionVoltageScan
    source: MappedReturnFunctionVoltageMismatch

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_mapped_return_function_voltage(self.source, self.scan.coverage)
        if (
            self.scan.by_pin.get(self.source.contact.component_pin) != self.source
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject
            != f"{self.source.contact.component_pin}: mapped return voltage mismatch"
        ):
            raise ValueError("Mapped voltage label candidate must match current source")


def mapped_return_function_voltage_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[Candidate, ...]:
    if coverage is None:
        return ()
    scan = MappedReturnFunctionVoltageScan(observed, coverage)
    return tuple(
        MappedReturnFunctionVoltageCandidate(
            RULE_ID,
            f"{source.contact.component_pin}: mapped return voltage mismatch",
            "The reviewed zero-volt return domain differs from the native pin voltage label. "
            "Review the interface map and pinout. Labels do not establish actual voltage.",
            project_mapped_return_function_voltage(source, scan.coverage).evidence,
            scan,
            source,
        )
        for source in scan.findings
    )
