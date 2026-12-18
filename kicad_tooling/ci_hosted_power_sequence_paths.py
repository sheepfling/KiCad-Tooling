"""Native three-stage sequence deadline acceptance controls."""

from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint import evaluate
from .hwrepo.models import DesignLintPolicy
from .hwrepo.power_sequence_models import PowerSequenceMap


def native_sequence_path_map(template: PowerSequenceMap) -> PowerSequenceMap:
    """Adapt the three-stage fixture to its ordered PG-to-enable path."""
    data = template.model_dump()
    data["stages"][0]["enable"]["net"] = "CONTROL_ON"
    data["stages"][0]["enable_control"] = "always_on"
    data["stages"][1]["enable"]["net"] = "GOOD_A"
    for index, latest in ((0, 0.5), (1, 0.7)):
        data["stages"][index]["timing"] = {
            "output_valid_latest_ms": 0.3,
            "power_good_earliest_ms": 0.3,
            "power_good_latest_ms": latest,
            "basis": "Synthetic native fixture stage timing",
        }
    data["dependencies"] = (
        {
            "id": "a-before-b",
            "predecessor_stage": "rail-a",
            "successor_stage": "rail-b",
            "signal_net": "GOOD_A",
            "basis": "Synthetic first dependency",
            "timing": {
                "propagation_minimum_ms": 0,
                "propagation_maximum_ms": 0.2,
                "required_separation_ms": 0,
                "basis": "Synthetic first propagation",
            },
        },
        {
            "id": "b-before-c",
            "predecessor_stage": "rail-b",
            "successor_stage": "rail-c",
            "signal_net": "GOOD_B",
            "basis": "Synthetic second dependency",
            "timing": {
                "propagation_minimum_ms": 0,
                "propagation_maximum_ms": 0.3,
                "required_separation_ms": 0,
                "basis": "Synthetic second propagation",
            },
        },
    )
    data["path_deadlines"] = (
        {
            "id": "startup",
            "dependency_ids": ("a-before-b", "b-before-c"),
            "latest_enable_ms": 1.7,
            "earliest_enable_ms": 0.6,
            "final_output_valid_min_after_enable_ms": 0.1,
            "earliest_output_valid_ms": 0.7,
            "earliest_output_valid_basis": "Synthetic minimum settling",
            "basis": "Synthetic enable budget",
            "final_output_valid_max_after_enable_ms": 0.3,
            "output_valid_deadline_ms": 2,
            "output_valid_basis": "Synthetic output settling",
        },
    )
    return PowerSequenceMap.model_validate(data)


def verify_native_sequence_path(coach: ContractCoachReport, sequence: PowerSequenceMap) -> None:
    """Exercise both deadline boundaries on the same native topology."""
    for enable, output, earliest, earliest_output, expected in (
        (1.7, 2, 0.6, 0.7, "PASS"),
        (1.69, 2, 0.6, 0.7, "REVIEW"),
        (1.7, 1.99, 0.6, 0.7, "REVIEW"),
        (1.7, 2, 0.61, 0.7, "REVIEW"),
        (1.7, 2, 0.6, 0.71, "REVIEW"),
    ):
        data = sequence.model_dump()
        data["path_deadlines"][0].update(
            latest_enable_ms=enable,
            output_valid_deadline_ms=output,
            earliest_enable_ms=earliest,
            earliest_output_valid_ms=earliest_output,
        )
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
            raise ValueError("Native sequence path deadline produced unexpected results")
        if findings and not any(
            "deadline" in issue
            or "earliest final enable" in issue
            or "earliest output valid" in issue
            for issue in findings[0].evidence["issues"]
        ):
            raise ValueError("Native sequence path deadline lost timing evidence")
