"""Summarize independently reviewed candidate-only cohort prompts."""

from .cohort_measurement_models import CohortUnit


def incremental_prompt_metrics(units: tuple[CohortUnit, ...]) -> dict[str, object]:
    """Keep duplicate, unsupported and unresolved observations out of the denominator."""
    prompts = tuple(
        unit
        for unit in units
        if unit.applicability == "supported"
        and unit.baseline == "quiet"
        and unit.candidate == "prompt"
    )
    actionable = sum(unit.disposition == "actionable_policy_gap" for unit in prompts)
    no_action = sum(unit.disposition == "documented_no_action" for unit in prompts)
    unresolved = len(prompts) - actionable - no_action
    return {
        "candidate_only_prompts": len(prompts),
        "actionable": actionable,
        "documented_no_action": no_action,
        "unresolved": unresolved,
        "actionable_fraction": actionable / len(prompts) if prompts and not unresolved else None,
    }
