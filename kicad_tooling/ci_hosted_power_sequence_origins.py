"""Native controls for independently timed startup roots."""

from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint import evaluate
from .hwrepo.models import DesignLintPolicy
from .hwrepo.power_sequence_models import PowerSequenceMap


def native_sequence_origins_map(template: PowerSequenceMap) -> PowerSequenceMap:
    data = template.model_dump()
    root = dict(data["stages"][0])
    root["id"] = "rail-e"
    for role, pin, net in (
        ("output", "2", "RAIL_E"),
        ("power_good", "3", "GOOD_E"),
        ("enable", "1", "CONTROL_E"),
    ):
        root[role] = {
            **root[role],
            "reference": "U5",
            "pin": f"U5.{pin}",
            "part_id": "SYNTH-REG-E",
            "net": net,
        }
    data["stages"] = (*data["stages"], root)
    data["dependencies"][2].update(predecessor_stage="rail-e", signal_net="GOOD_E")
    data["stages"][3]["enable"]["net"] = "GOOD_E"
    data["join_deadlines"][0].update(
        latest_enable_ms=2.3,
        earliest_enable_ms=0.8,
        output_valid_earliest_ms=0.9,
        output_valid_latest_ms=2.6,
        origins={
            "event": "Synthetic common power-on",
            "basis": "Reviewed independent root delays",
            "offsets": (
                {"path_id": "startup", "earliest_ms": 0, "latest_ms": 0.1},
                {"path_id": "alternate", "earliest_ms": 0.2, "latest_ms": 0.4},
            ),
        },
    )
    return PowerSequenceMap.model_validate(data)


def verify_native_sequence_origins(coach: ContractCoachReport, sequence: PowerSequenceMap) -> None:
    for deadline, expected in ((2.3, "PASS"), (2.29, "REVIEW")):
        data = sequence.model_dump()
        data["join_deadlines"][0]["latest_enable_ms"] = deadline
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
            raise ValueError("Native independent-root timing produced unexpected results")
        if findings and not any(
            "all-of enable" in issue for issue in findings[0].evidence["issues"]
        ):
            raise ValueError("Native independent-root timing lost evidence")
