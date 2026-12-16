"""Synthetic source-backed IC decoupling acceptance used by the native lane."""

from __future__ import annotations

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.ic_capacitance_bounds import IcCapacitanceBounds
from kicad_tooling.hwrepo.ic_capacitor_voltage_envelope import IcCapacitorVoltageEnvelope
from kicad_tooling.hwrepo.ic_decoupling_models import (
    IcDecouplingCapacitorRequirement,
    IcDecouplingMap,
    IcDecouplingRequirement,
)
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract

RULE_ID = "power.ic_decoupling_below_project_minimum"


def source_backed_ic_decoupling_result(
    observed: NetlistContract,
    *,
    project_id: str,
    netlist_sha256: str,
) -> tuple[str, tuple[str, ...]]:
    """Evaluate the synthetic 100 nF boundary map against one native netlist."""
    requirement = IcDecouplingRequirement(
        id="synthetic-u1-vdd-decoupling",
        basis="Synthetic native fixture minimum: 100 nF nominal total",
        ic_reference="U1",
        expected_ic_value="Synthetic IC",
        expected_ic_symbol="Lint:PowerInput",
        expected_ic_footprint="Synthetic:QFN",
        power_pin="U1.1",
        power_net="+3V3",
        return_net="GND",
        minimum_total_capacitance_pf=100_000.0,
        capacitors=(
            IcDecouplingCapacitorRequirement(
                reference="C1",
                expected_symbol="Device:C",
                expected_footprint="Synthetic:0603",
                power_pin="C1.1",
                return_pin="C1.2",
            ),
        ),
    )
    report = evaluate(
        project_id,
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=project_id,
            observed=observed,
            netlist_sha256=netlist_sha256,
        ),
        DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(requirement,))),
    )
    receipt = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    if receipt.status != "EVALUATED" or receipt.netlist_sha256 != netlist_sha256:
        raise ValueError("Native IC decoupling receipt is not bound to the current netlist")
    if report.status == "PASS":
        missing_return = requirement.model_copy(update={"return_pin": "U1.99"})
        return_report = evaluate(
            project_id,
            ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=project_id,
                observed=observed,
                netlist_sha256=netlist_sha256,
            ),
            DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(missing_return,))),
        )
        if not any(
            item.rule_id == RULE_ID and "U1.99" in item.message for item in return_report.findings
        ):
            raise ValueError("Native missing IC return pin did not request review")
        capacitor = requirement.capacitors[0].model_copy(
            update={"retained_capacitance_fraction": 0.5}
        )
        retained = requirement.model_copy(update={"capacitors": (capacitor,)})
        derated = evaluate(
            project_id,
            ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=project_id,
                observed=observed,
                netlist_sha256=netlist_sha256,
            ),
            DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(retained,))),
        )
        if not any(
            item.rule_id == RULE_ID and "effective_total_capacitance_pf" in item.evidence
            for item in derated.findings
        ):
            raise ValueError("Native capacitor retention did not produce effective-value evidence")
        capacitor = requirement.capacitors[0].model_copy(
            update={
                "capacitance_bounds": IcCapacitanceBounds(
                    tolerance_fraction=0.9,
                    bias_fraction=0.5,
                    temperature_fraction=0.8,
                    basis="Synthetic sequential operating bounds",
                )
            }
        )
        bounded = requirement.model_copy(update={"capacitors": (capacitor,)})
        bounded_report = evaluate(
            project_id,
            ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=project_id,
                observed=observed,
                netlist_sha256=netlist_sha256,
            ),
            DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(bounded,))),
        )
        if not any(
            item.rule_id == RULE_ID and "capacitance_bounds_C1" in item.evidence
            for item in bounded_report.findings
        ):
            raise ValueError("Native capacitance bounds did not produce review evidence")
    subjects = tuple(sorted(item.subject for item in report.findings if item.rule_id == RULE_ID))
    return report.status, subjects


def verify_native_capacitor_identity(
    observed: NetlistContract, *, project_id: str, netlist_sha256: str
) -> None:
    """Check exact reviewed part identity using the custom native capacitor fixture."""
    requirement = IcDecouplingRequirement(
        id="synthetic-u1-vdd-identity",
        basis="Synthetic exact-part decoupling requirement",
        ic_reference="U1",
        expected_ic_value="Synthetic IC",
        expected_ic_symbol="Lint:PowerInput",
        expected_ic_part_id="synthetic-ic-123",
        expected_ic_footprint="Synthetic:QFN",
        power_pin="U1.1",
        power_net="+3V3",
        return_net="GND",
        minimum_total_capacitance_pf=100_000,
        capacitors=(
            IcDecouplingCapacitorRequirement(
                reference="C1",
                expected_symbol="Vendor:CAP123",
                expected_footprint="Synthetic:CAP123_0603",
                expected_part_id="synthetic-decoupling-capacitor",
                power_pin="C1.1",
                return_pin="C1.2",
            ),
        ),
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id=project_id,
        observed=observed,
        netlist_sha256=netlist_sha256,
    )
    for part_id, expected in (
        ("synthetic-decoupling-capacitor", False),
        ("synthetic-other-capacitor", True),
    ):
        cap = requirement.capacitors[0].model_copy(update={"expected_part_id": part_id})
        mapped = requirement.model_copy(update={"capacitors": (cap,)})
        report = evaluate(
            project_id,
            coach,
            DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(mapped,))),
        )
        findings = [item for item in report.findings if item.rule_id == RULE_ID]
        if bool(findings) != expected:
            raise ValueError(
                "Native capacitor part identity did not match the reviewed requirement"
            )

    for function, fault in (("VDD", False), ("VDDIO", True)):
        mapped = requirement.model_copy(update={"expected_power_function": function})
        report = evaluate(
            project_id,
            coach,
            DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(mapped,))),
        )
        findings = [item for item in report.findings if item.rule_id == RULE_ID]
        if len(findings) != int(fault) or (
            fault and "U1.1 function" not in str(findings[0].evidence)
        ):
            raise ValueError("Native IC supply function differs from the reviewed requirement")

    mismatched = requirement.model_copy(update={"expected_ic_part_id": "synthetic-ic-other"})
    report = evaluate(
        project_id,
        coach,
        DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(mismatched,))),
    )
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    if len(findings) != 1 or "U1 PART_ID" not in str(findings[0].evidence):
        raise ValueError("Native IC part substitution did not produce identity review")

    for power_function, return_function, fault in (("1", "2", False), ("2", "1", True)):
        cap = requirement.capacitors[0].model_copy(
            update={
                "expected_power_function": power_function,
                "expected_return_function": return_function,
            }
        )
        mapped = requirement.model_copy(update={"capacitors": (cap,)})
        report = evaluate(
            project_id,
            coach,
            DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(mapped,))),
        )
        findings = [item for item in report.findings if item.rule_id == RULE_ID]
        if len(findings) != int(fault) or (
            fault and "C1.1 function" not in str(findings[0].evidence)
        ):
            raise ValueError("Native capacitor pin functions differ from the reviewed orientation")

    for stress, fault in ((5.0, False), (5.01, True)):
        envelope = IcCapacitorVoltageEnvelope(
            rated_working_voltage_v=10,
            maximum_expected_voltage_v=stress,
            maximum_utilization_fraction=0.5,
            rating_basis="Synthetic working rating",
            stress_basis="Synthetic maximum differential voltage",
        )
        cap = requirement.capacitors[0].model_copy(update={"voltage_envelope": envelope})
        mapped = requirement.model_copy(update={"capacitors": (cap,)})
        report = evaluate(
            project_id,
            coach,
            DesignLintPolicy(ic_decoupling_map=IcDecouplingMap(requirements=(mapped,))),
        )
        findings = [item for item in report.findings if item.rule_id == RULE_ID]
        if len(findings) != int(fault) or (
            fault and "voltage_envelope_C1" not in findings[0].evidence
        ):
            raise ValueError("Native capacitor voltage envelope did not match the reviewed limit")
