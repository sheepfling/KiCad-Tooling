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
