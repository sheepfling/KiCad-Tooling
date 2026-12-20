"""Native supply-pin coverage controls using the multi-supply IC fixture."""

from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint import evaluate
from .hwrepo.ic_decoupling_models import (
    IcDecouplingCapacitorRequirement,
    IcDecouplingExclusion,
    IcDecouplingMap,
    IcDecouplingRequirement,
)
from .hwrepo.models import DesignLintPolicy
from .hwrepo.netlist_contract_models import NetlistContract


def verify_native_ic_decoupling_coverage(observed: NetlistContract, netlist_sha256: str) -> None:
    """Check an omitted supply pin and an explicitly reviewed exclusion."""
    mapping = IcDecouplingMap(
        requirements=(
            IcDecouplingRequirement(
                id="synthetic-vdd",
                basis="Synthetic coverage requirement",
                ic_reference="U1",
                expected_ic_value="Synthetic multi-supply IC",
                expected_ic_symbol="Lint:MultiSupplyIC",
                expected_ic_footprint="Synthetic:MultiSupplyIC",
                power_pin="U1.1",
                power_net="+3V3",
                return_net="GND",
                minimum_total_capacitance_pf=100_000,
                capacitors=(
                    IcDecouplingCapacitorRequirement(
                        reference="C1",
                        expected_symbol="Device:C",
                        expected_footprint="Synthetic:0603",
                        power_pin="C1.1",
                        return_pin="C1.2",
                    ),
                ),
            ),
        )
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256=netlist_sha256,
    )
    for configured, count in (
        (mapping, 1),
        (
            mapping.model_copy(
                update={
                    "excluded_pins": (
                        IcDecouplingExclusion(
                            pin="U1.2",
                            expected_function="VDDIO",
                            basis="Synthetic reviewed exclusion",
                        ),
                    )
                }
            ),
            0,
        ),
    ):
        report = evaluate("synthetic", coach, DesignLintPolicy(ic_decoupling_map=configured))
        findings = [
            item for item in report.findings if item.rule_id == "power.ic_decoupling_pin_unreviewed"
        ]
        if len(findings) != count or (count and findings[0].evidence["power_pin"] != ("U1.2",)):
            raise ValueError(
                f"Native IC supply-pin coverage differs from the authored control: expected {count}, findings {[(f.subject, dict(f.evidence)) for f in findings]}"
            )

    missing_types = dict(observed.pin_electrical_types)
    missing_types.pop("U1.2", None)
    missing = observed.model_copy(update={"pin_electrical_types": missing_types})
    incomplete_coach = coach.model_copy(update={"observed": missing})
    report = evaluate("synthetic", incomplete_coach, DesignLintPolicy(ic_decoupling_map=mapping))
    findings = [
        item for item in report.findings if item.rule_id == "power.ic_decoupling_pin_unreviewed"
    ]
    if len(findings) != 1 or "electrical-type" not in findings[0].evidence["coverage_reason"][0]:
        raise ValueError("Native supply function without electrical type must request review")


def verify_native_ic_device_coverage(observed: NetlistContract, netlist_sha256: str) -> None:
    """Exercise opt-in IC inventory against the native multi-supply component."""
    from .hwrepo.ic_decoupling_models import IcDecouplingDeviceExclusion

    mapping = IcDecouplingMap(
        review_all_ics=True,
        requirements=(
            IcDecouplingRequirement(
                id="synthetic-u9",
                basis="Synthetic inventory scope",
                ic_reference="U9",
                expected_ic_value="Synthetic IC",
                expected_ic_symbol="Synthetic:Logic",
                expected_ic_footprint="Synthetic:QFN",
                power_pin="U9.1",
                power_net="+3V3",
                return_net="GND",
                minimum_total_capacitance_pf=100_000,
                capacitors=(
                    IcDecouplingCapacitorRequirement(
                        reference="C1",
                        expected_symbol="Device:C",
                        expected_footprint="Synthetic:0603",
                        power_pin="C1.1",
                        return_pin="C1.2",
                    ),
                ),
            ),
        ),
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256=netlist_sha256,
    )
    exclusion = IcDecouplingDeviceExclusion(
        reference="U1",
        expected_symbol="Lint:MultiSupplyIC",
        expected_footprint="Synthetic:MultiSupplyIC",
        expected_value="Synthetic multi-supply IC",
        basis="Synthetic reviewed exclusion",
    )
    for policy_map, count in (
        (mapping, 1),
        (mapping.model_copy(update={"excluded_ics": (exclusion,)}), 0),
    ):
        report = evaluate("synthetic", coach, DesignLintPolicy(ic_decoupling_map=policy_map))
        findings = [
            item
            for item in report.findings
            if item.rule_id == "power.ic_decoupling_pin_unreviewed"
            and "ic_reference_review" in item.evidence
        ]
        if len(findings) != count or (
            count and findings[0].evidence["ic_reference_review"] != ("U1",)
        ):
            raise ValueError("Native IC inventory does not match the reviewed scope")
