"""Paired synthetic detection metrics with explicit observation denominators."""

from .cohort_measurement_models import CohortMutation


def paired_mutation_metrics(mutations: tuple[CohortMutation, ...]) -> dict[str, object]:
    """Exclude unavailable or unpaired observations from both denominators."""
    result: dict[str, object] = {}
    for case in ("fault", "control"):
        paired = tuple(
            item
            for item in mutations
            if item.case == case
            and item.observed != "unavailable"
            and item.baseline_observed in {"prompt", "quiet"}
        )
        baseline = sum(item.baseline_observed == "prompt" for item in paired)
        candidate = sum(item.observed == "prompt" for item in paired)
        result[case] = {
            "total": sum(item.case == case for item in mutations),
            "paired": len(paired),
            "unpaired": sum(item.case == case for item in mutations) - len(paired),
            "baseline_prompt_rate": baseline / len(paired) if paired else None,
            "candidate_prompt_rate": candidate / len(paired) if paired else None,
            "prompt_rate_delta": (candidate - baseline) / len(paired) if paired else None,
        }
    return result
