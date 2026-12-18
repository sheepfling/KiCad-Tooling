"""Native all-of startup join controls for the synthetic parallel fixture."""

from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint import evaluate
from .hwrepo.models import DesignLintPolicy
from .hwrepo.power_sequence_models import PowerSequenceMap


def native_sequence_join_map(template: PowerSequenceMap) -> PowerSequenceMap:
    """Map two parallel regulators whose power-good outputs share the final enable."""
    data = template.model_dump()
    branch = dict(data["stages"][1])
    branch["id"] = "rail-d"
    for role, pin, net in (
        ("output", "2", "RAIL_D"),
        ("power_good", "3", "GOOD_B"),
        ("enable", "1", "GOOD_A"),
    ):
        branch[role] = {
            **branch[role],
            "reference": "U4",
            "pin": f"U4.{pin}",
            "part_id": "SYNTH-REG-D",
            "net": net,
        }
    branch["timing"] = {
        **branch["timing"],
        "power_good_earliest_ms": 0.4,
        "power_good_latest_ms": 0.9,
    }
    data["stages"] = (*data["stages"], branch)
    first, second = data["dependencies"]
    data["dependencies"] = (
        first,
        second,
        {**first, "id": "a-before-d", "successor_stage": "rail-d"},
        {**second, "id": "d-before-c", "predecessor_stage": "rail-d"},
    )
    data["path_deadlines"] = (
        *data["path_deadlines"],
        {
            "id": "alternate",
            "dependency_ids": ("a-before-d", "d-before-c"),
            "latest_enable_ms": 2,
            "basis": "Synthetic alternate path",
        },
    )
    data["join_deadlines"] = (
        {
            "id": "both-ready",
            "path_ids": ("startup", "alternate"),
            "latest_enable_ms": 1.9,
            "earliest_enable_ms": 0.7,
            "basis": "Synthetic reviewed wired all-of power-good signals",
            "output_settling_min_ms": 0.1,
            "output_settling_max_ms": 0.3,
            "output_valid_earliest_ms": 0.8,
            "output_valid_latest_ms": 2.2,
            "output_valid_basis": "Synthetic final-stage settling",
        },
    )
    return PowerSequenceMap.model_validate(data)


def verify_native_sequence_join(coach: ContractCoachReport, sequence: PowerSequenceMap) -> None:
    for latest, earliest, expected in (
        (1.9, 0.7, "PASS"),
        (1.89, 0.7, "REVIEW"),
        (1.9, 0.71, "REVIEW"),
    ):
        data = sequence.model_dump()
        data["join_deadlines"][0].update(latest_enable_ms=latest, earliest_enable_ms=earliest)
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
            raise ValueError("Native all-of join produced unexpected results")
        if findings and not any(
            "all-of enable" in issue for issue in findings[0].evidence["issues"]
        ):
            raise ValueError("Native all-of join lost timing evidence")


def verify_native_join_output(coach: ContractCoachReport, sequence: PowerSequenceMap) -> None:
    """Exercise both output window limits against the native topology."""
    for earliest, latest, expected in (
        (0.8, 2.2, "PASS"),
        (0.81, 2.2, "REVIEW"),
        (0.8, 2.19, "REVIEW"),
    ):
        data = sequence.model_dump()
        data["join_deadlines"][0].update(
            output_valid_earliest_ms=earliest, output_valid_latest_ms=latest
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
            raise ValueError("Native join output window produced unexpected results")
        if findings and not any(
            "all-of output valid" in issue for issue in findings[0].evidence["issues"]
        ):
            raise ValueError("Native join output window lost timing evidence")


def verify_native_join_delay(coach: ContractCoachReport, sequence: PowerSequenceMap) -> None:
    """Check reviewed control propagation after the last input."""
    for deadline, expected in ((2.1, "PASS"), (2.09, "REVIEW")):
        data = sequence.model_dump()
        data["join_deadlines"][0].update(
            propagation={"minimum_ms": 0.1, "maximum_ms": 0.2, "basis": "Synthetic control"},
            latest_enable_ms=deadline,
            output_valid_latest_ms=2.4,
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
            raise ValueError("Native join propagation produced unexpected results")
        if findings and not any(
            "all-of enable" in issue for issue in findings[0].evidence["issues"]
        ):
            raise ValueError("Native join propagation lost timing evidence")
