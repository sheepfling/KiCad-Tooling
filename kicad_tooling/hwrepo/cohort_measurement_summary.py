"""Summarize independent cohort review and synthetic mutation evidence."""

from collections import Counter
from statistics import mean

from .cohort_incremental_metrics import incremental_prompt_metrics
from .cohort_measurement_models import CohortMeasurement
from .cohort_paired_metrics import paired_mutation_metrics
from .cohort_timing_metrics import paired_timing_changes


def summarize_cohort_measurement(record: CohortMeasurement) -> dict[str, object]:
    """Count evidence separately, withholding rates while review is unresolved."""
    applicability = Counter(unit.applicability for unit in record.units)
    supported = tuple(unit for unit in record.units if unit.applicability == "supported")
    prompted = tuple(unit for unit in supported if unit.candidate == "prompt")
    dispositions = Counter(unit.disposition or "unresolved" for unit in prompted)
    unresolved = dispositions["unresolved"]
    timed = tuple(
        unit
        for unit in supported
        if unit.baseline_minutes is not None and unit.assisted_minutes is not None
    )
    mutation_counts = Counter(
        f"{case}:{outcome}"
        for mutation in record.mutations
        for case, outcome in (
            (
                mutation.case,
                (
                    "unavailable"
                    if mutation.observed == "unavailable"
                    else "pass"
                    if mutation.observed == mutation.expected
                    else "miss"
                ),
            ),
        )
    )
    paired = Counter(
        (mutation.case, mutation.baseline_observed, mutation.observed)
        for mutation in record.mutations
        if mutation.baseline_observed in {"prompt", "quiet"}
        and mutation.observed in {"prompt", "quiet"}
    )
    return {
        "measurement_id": record.measurement_id,
        "evidence_sha256": record.evidence_sha256,
        "reproducibility": "identified" if record.run_identity is not None else "unrecorded",
        "applicability": {
            key: applicability[key] for key in ("supported", "incomplete", "unsupported", "DNP")
        },
        "supported_prompted": len(prompted),
        "supported_non_findings": len(supported) - len(prompted),
        "prompt_dispositions": {
            key: dispositions[key]
            for key in (
                "actionable_policy_gap",
                "documented_no_action",
                "baseline_duplicate",
                "unresolved",
            )
        },
        "unique_actionable_prompts": dispositions["actionable_policy_gap"],
        "baseline_only_prompts": sum(
            unit.baseline == "prompt" and unit.candidate == "quiet" for unit in supported
        ),
        "false_prompt_rate": (
            dispositions["documented_no_action"] / len(prompted)
            if prompted and not unresolved
            else None
        ),
        "seeded_mutations": {
            key: mutation_counts[key]
            for key in (
                "fault:pass",
                "fault:miss",
                "fault:unavailable",
                "control:pass",
                "control:miss",
                "control:unavailable",
            )
        },
        "paired_mutations": {
            "fault_candidate_only": paired["fault", "quiet", "prompt"],
            "fault_baseline_only": paired["fault", "prompt", "quiet"],
            "fault_both": paired["fault", "prompt", "prompt"],
            "fault_neither": paired["fault", "quiet", "quiet"],
            "control_candidate_only_prompt": paired["control", "quiet", "prompt"],
            "control_baseline_only_prompt": paired["control", "prompt", "quiet"],
            "control_both_prompt": paired["control", "prompt", "prompt"],
            "control_both_quiet": paired["control", "quiet", "quiet"],
            "unpaired": len(record.mutations) - sum(paired.values()),
        },
        "paired_mutation_metrics": paired_mutation_metrics(record.mutations),
        "incremental_prompt_metrics": incremental_prompt_metrics(record.units),
        "paired_timing": {
            "units": len(timed),
            "baseline_mean_minutes": mean(
                unit.baseline_minutes for unit in timed if unit.baseline_minutes is not None
            )
            if timed
            else None,
            "assisted_mean_minutes": mean(
                unit.assisted_minutes for unit in timed if unit.assisted_minutes is not None
            )
            if timed
            else None,
        },
        "paired_timing_changes": paired_timing_changes(record.units),
    }
