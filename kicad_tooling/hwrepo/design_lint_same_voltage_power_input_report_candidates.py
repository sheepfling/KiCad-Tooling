"""Build and restore same-voltage power-input report candidates."""

from __future__ import annotations

from collections.abc import Iterable

from .component_power_input_domains import SplitPowerInputDomains
from .design_lint_power_candidate_evidence import (
    PowerCandidate,
    same_voltage_power_input_candidate,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .same_voltage_power_input_report_models import (
    SameVoltagePowerInputAssignmentSource,
    SameVoltagePowerInputSplitSource,
)

RULE_ID: DesignLintRuleId = "component.same_voltage_power_inputs_split"


def same_voltage_power_input_source_rows_from_candidates(
    candidates: Iterable[Candidate],
    *,
    netlist_sha256: Digest | None,
) -> tuple[SameVoltagePowerInputSplitSource, ...]:
    """Retain complete scanner source rows for the matching rule candidates."""
    rows: list[SameVoltagePowerInputSplitSource] = []
    for candidate in candidates:
        if candidate.rule_id != RULE_ID:
            continue
        match candidate:
            case PowerCandidate(source_evidence=SplitPowerInputDomains() as source):
                pass
            case _:
                raise ValueError("Same-voltage power-input candidates require typed scan sources")
        if set(source.pin_functions) != set(source.pins) or set(source.function_keys) != set(
            source.pins
        ):
            raise ValueError("Same-voltage power-input source is missing native function evidence")
        assignments = tuple(
            SameVoltagePowerInputAssignmentSource(
                pin=pin,
                native_function=source.pin_functions[pin],
                function_key=source.function_keys[pin],
                net=nets[0],
            )
            for pin, nets in source.pins.items()
            if len(nets) == 1
        )
        if len(assignments) != len(source.pins):
            raise ValueError("Same-voltage power-input sources require one net per pin")
        rows.append(
            SameVoltagePowerInputSplitSource(
                reference=source.reference,
                symbol=source.symbol,
                nominal_voltage=source.nominal_voltage,
                netlist_sha256=netlist_sha256,
                assignments=assignments,
            )
        )
    return tuple(rows)


def same_voltage_power_input_candidate_from_source(
    source: SameVoltagePowerInputSplitSource,
) -> PowerCandidate:
    """Restore the candidate projection from a report's typed source row."""
    return same_voltage_power_input_candidate(
        SplitPowerInputDomains(
            reference=source.reference,
            symbol=source.symbol,
            nominal_voltage=source.nominal_voltage,
            pins={item.pin: (item.net,) for item in source.assignments},
            pin_functions={item.pin: item.native_function for item in source.assignments},
            function_keys={item.pin: item.function_key for item in source.assignments},
        )
    )
