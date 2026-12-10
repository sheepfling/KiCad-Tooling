"""I2C pull-up theme candidate evaluation with explicit coverage input."""

from __future__ import annotations

from .design_lint_i2c_pullup_candidate_evidence import (
    i2c_pullup_candidate_from_source_evidence,
)
from .design_lint_types import Candidate
from .electrical_contract_source_binding import electrical_contract_source_matches
from .i2c_pullup_heuristics import (
    i2c_buses_with_low_equivalent_pullup_resistance,
    i2c_buses_with_multiple_pullup_rail_families,
    i2c_buses_without_local_pullups,
)
from .i2c_pullup_inputs import I2cPullupSnifferInput


def i2c_pullup_theme_candidates(
    inputs: I2cPullupSnifferInput,
) -> tuple[Candidate, ...]:
    """Build I2C pull-up topology review prompts."""
    observed = inputs.observed
    i2c_pullup_heuristic_coverage = inputs.coverage
    found: list[Candidate] = []
    covered_entries = tuple(
        entry
        for entry in (
            *i2c_pullup_heuristic_coverage.entries,
            *i2c_pullup_heuristic_coverage.voltage_entries,
        )
        if entry.status == "COVERED"
    )
    coverage_has_current_source = not covered_entries or electrical_contract_source_matches(
        i2c_pullup_heuristic_coverage.source_path,
        i2c_pullup_heuristic_coverage.source_sha256,
        inputs.electrical_contract_source_identity,
    )
    pullup_coverage_entries = (
        ()
        if i2c_pullup_heuristic_coverage.status == "BLOCKED"
        else tuple(
            entry
            for entry in i2c_pullup_heuristic_coverage.entries
            if entry.status != "COVERED" or coverage_has_current_source
        )
    )
    covered_i2c_pullup_gaps = {
        (entry.sda_net.casefold(), entry.scl_net.casefold(), entry.missing_lines)
        for entry in pullup_coverage_entries
        if entry.status == "COVERED"
    }
    for bus in i2c_buses_without_local_pullups(observed):
        if (
            bus.sda_net.casefold(),
            bus.scl_net.casefold(),
            bus.missing_lines,
        ) in covered_i2c_pullup_gaps:
            continue
        found.append(i2c_pullup_candidate_from_source_evidence(bus))
    for bus in i2c_buses_with_low_equivalent_pullup_resistance(observed):
        found.append(i2c_pullup_candidate_from_source_evidence(bus))
    for bus in i2c_buses_with_multiple_pullup_rail_families(observed):
        found.append(i2c_pullup_candidate_from_source_evidence(bus))
    for entry in i2c_pullup_heuristic_coverage.voltage_entries:
        if entry.status != "OPEN" and not (
            entry.status == "COVERED" and not coverage_has_current_source
        ):
            continue
        review_entry = (
            entry.model_copy(update={"status": "OPEN"}) if entry.status == "COVERED" else entry
        )
        found.append(i2c_pullup_candidate_from_source_evidence(review_entry))
    return tuple(found)
