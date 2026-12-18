"""Validate reviewed power-good limits against a native pull-up export."""

from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint import evaluate
from .hwrepo.models import DesignLintPolicy
from .hwrepo.power_sequence_models import PowerSequenceMap


def verify_native_power_good_limits(coach: ContractCoachReport, sequence: PowerSequenceMap) -> None:
    """Exercise passing and failing power allowances on the same native topology."""
    for allowable, expected in ((0.003, "PASS"), (0.002, "REVIEW")):
        data = sequence.model_dump()
        pullup = data["stages"][0]["power_good_pullup"]
        pullup.update(
            supply_voltage={
                "minimum_v": 3,
                "maximum_v": 3.3,
                "maximum_drop_v": 0,
                "source": "Synthetic supply",
                "conditions": "Continuous",
            },
            sink_limits={
                "low_minimum_v": 0,
                "low_maximum_v": 0.4,
                "sink_capacity_ma": 2,
                "source": "Synthetic sink",
                "conditions": "Asserted",
            },
            resistor_power_limit={
                "allowable_w": allowable,
                "maximum_utilization_fraction": 1,
                "source": "Synthetic derating",
                "conditions": "Continuous",
            },
        )
        report = evaluate(
            coach.project_id,
            coach,
            DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data)),
        )
        findings = tuple(
            f for f in report.findings if f.rule_id == "power.mapped_sequence_dependency_mismatch"
        )
        if report.status != expected or len(findings) != int(expected == "REVIEW"):
            raise ValueError("Native power-good power allowance produced unexpected results")
        if findings and not any("dissipation" in issue for issue in findings[0].evidence["issues"]):
            raise ValueError("Native power-good power finding lost dissipation evidence")


def verify_native_power_off_clamp(coach: ContractCoachReport, sequence: PowerSequenceMap) -> None:
    """Check injection limits using the native pull-up and reviewed off-state bounds."""
    for allowable, additional_ma, expected in (
        (1.0, 0, "PASS"),
        (0.5, 0, "REVIEW"),
        (1.0, 0.5, "REVIEW"),
    ):
        data = sequence.model_dump()
        data["dependencies"][0]["power_off_limits"] = {
            "pullup_maximum_v": 3.3,
            "receiver_absolute_maximum_v": 3.3,
            "source": "Synthetic off state",
            "conditions": "Receiver off",
            "clamp_current": {
                "clamp_minimum_v": 0.3,
                "allowable_injection_ma": allowable,
                "source": "Synthetic clamp",
                "conditions": "Receiver off",
            },
            "additional_source_load": {
                "maximum_source_ma": additional_ma,
                "source": "Synthetic auxiliary driver",
                "conditions": "Driver active while receiver is off",
            },
        }
        report = evaluate(
            coach.project_id,
            coach,
            DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data)),
        )
        findings = tuple(
            f for f in report.findings if f.rule_id == "power.mapped_sequence_dependency_mismatch"
        )
        if report.status != expected or len(findings) != int(expected == "REVIEW"):
            raise ValueError("Native power-off clamp limit produced unexpected results")
        if findings and not any(
            "clamp injection" in issue for issue in findings[0].evidence["issues"]
        ):
            raise ValueError("Native power-off clamp finding lost injection evidence")
        if additional_ma and not any(
            "Synthetic auxiliary driver" in issue for issue in findings[0].evidence["issues"]
        ):
            raise ValueError("Native power-off clamp finding lost additional source evidence")


def verify_native_shutdown_order(coach: ContractCoachReport, sequence: PowerSequenceMap) -> None:
    """Compare reviewed shutdown bounds using the pinned native topology."""
    for earliest, deadline, expected in (
        (0.3, 1.0, "PASS"),
        (0.29, 1.0, "REVIEW"),
        (0.3, 0.9, "REVIEW"),
    ):
        data = sequence.model_dump()
        data["dependencies"][0]["shutdown_timing"] = {
            "predecessor_invalid_earliest_ms": earliest,
            "predecessor_invalid_latest_ms": 1.0,
            "predecessor_invalid_deadline_ms": deadline,
            "successor_safe_latest_ms": 0.2,
            "required_separation_ms": 0.1,
            "basis": "Synthetic common shutdown event",
        }
        report = evaluate(
            coach.project_id,
            coach,
            DesignLintPolicy(power_sequence_map=PowerSequenceMap.model_validate(data)),
        )
        findings = tuple(
            item
            for item in report.findings
            if item.rule_id == "power.mapped_sequence_dependency_mismatch"
        )
        if report.status != expected or len(findings) != int(expected == "REVIEW"):
            raise ValueError("Native shutdown ordering produced unexpected results")
        if findings and not any(
            "successor-safe" in issue or "shutdown deadline" in issue
            for issue in findings[0].evidence["issues"]
        ):
            raise ValueError("Native shutdown ordering lost timing evidence")
