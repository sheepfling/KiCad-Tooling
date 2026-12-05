"""Prompt when visible I2C pull-ups lack an exact bus requirement."""

from __future__ import annotations

from dataclasses import dataclass, field

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .i2c_addressing import unmapped_i2c_responders
from .i2c_pullup_array_coverage import i2c_pullup_array_hints
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .netlist_contract_models import NetlistContract
from .resistor_paths import visible_resistor_pullups

RULE_ID: DesignLintRuleId = "bus.i2c_pullup_contract_coverage"


def _new_bus_lines() -> dict[str, str]:
    return {}


def _new_endpoint_pins() -> set[str]:
    return set()


@dataclass(slots=True)
class _BusPullupCoverageEvidence:
    sda_net: str
    scl_net: str
    lines: dict[str, str] = field(default_factory=_new_bus_lines)
    endpoint_pins: set[str] = field(default_factory=_new_endpoint_pins)


def i2c_pullup_contract_coverage_candidates(
    observed: NetlistContract,
    coverage: I2cPullupHeuristicCoverage,
) -> tuple[Candidate, ...]:
    """Ask for exact pull-up intent on current I2C buses with visible pull-ups.

    This detects requirement coverage only. The existing electrical contract
    comparison remains responsible for checking the authored limits and paths.
    """
    if coverage.status in {"NOT_APPLICABLE", "BLOCKED"} or coverage.netlist_sha256 is None:
        return ()

    visible_paths = visible_resistor_pullups(observed, include_device_r_symbol=True)
    uncovered: dict[tuple[str, str], _BusPullupCoverageEvidence] = {}
    for entry in coverage.voltage_entries:
        if entry.bus_id is not None:
            continue
        key = (entry.sda_net.casefold(), entry.scl_net.casefold())
        evidence = uncovered.setdefault(
            key,
            _BusPullupCoverageEvidence(sda_net=entry.sda_net, scl_net=entry.scl_net),
        )
        evidence.lines[entry.line] = entry.signal_net
        evidence.endpoint_pins.update(entry.endpoint_pins)
    for entry in coverage.connector_entries:
        if entry.bus_id is not None:
            continue
        key = (entry.sda_net.casefold(), entry.scl_net.casefold())
        evidence = uncovered.setdefault(
            key,
            _BusPullupCoverageEvidence(sda_net=entry.sda_net, scl_net=entry.scl_net),
        )
        evidence.lines.setdefault("SDA", entry.sda_net)
        evidence.lines.setdefault("SCL", entry.scl_net)
        evidence.endpoint_pins.update(entry.endpoint_pins)
    for entry in coverage.entries:
        if entry.bus_id is not None or not i2c_pullup_array_hints(
            observed, (entry.sda_net, entry.scl_net)
        ):
            continue
        key = (entry.sda_net.casefold(), entry.scl_net.casefold())
        evidence = uncovered.setdefault(
            key,
            _BusPullupCoverageEvidence(sda_net=entry.sda_net, scl_net=entry.scl_net),
        )
        evidence.lines.setdefault("SDA", entry.sda_net)
        evidence.lines.setdefault("SCL", entry.scl_net)
        evidence.endpoint_pins.update(_i2c_endpoint_pins(observed, entry.sda_net, entry.scl_net))

    candidates: list[Candidate] = []
    for pair in sorted(uncovered):
        bus = uncovered[pair]
        paths = tuple(
            sorted(
                {
                    f"{' + '.join(path.references)}={path.resistance_ohms:.6g}Ω to {path.rail_net}"
                    for signal_net in bus.lines.values()
                    for path in visible_paths.get(signal_net, ())
                },
                key=lambda item: (item.casefold(), item),
            )
        )
        array_hints = i2c_pullup_array_hints(observed, bus.lines.values())
        if not paths and not array_hints:
            continue
        endpoint_pins = tuple(
            sorted(
                bus.endpoint_pins,
                key=lambda item: (item.casefold(), item),
            )
        )
        visible_lines = tuple(
            f"{line}={bus.lines[line]}" for line in ("SDA", "SCL") if line in bus.lines
        )
        array_evidence = tuple(
            f"{item.reference} ({item.symbol}; {item.value}, "
            f"{item.element_resistance_ohms:g}Ω per element): "
            f"signals={','.join(item.signal_nets)}; rails={','.join(item.rail_nets)}"
            for item in array_hints
        )
        array_pin_assignments = tuple(
            assignment for item in array_hints for assignment in item.pin_assignments
        )
        evidence = {
            "ordered_bus_nets": (f"SDA={bus.sda_net}", f"SCL={bus.scl_net}"),
            "visible_pullup_lines": visible_lines,
            "visible_pullup_paths": paths,
            "possible_resistor_array_biases": array_evidence,
            "resistor_array_pin_assignments": array_pin_assignments,
            "endpoint_pins": endpoint_pins,
            "electrical_requirements_status": (coverage.status,),
            "electrical_requirements_path": (coverage.source_path or "not-configured",),
            "electrical_requirements_sha256": (coverage.source_sha256 or "not-available",),
            "native_netlist_sha256": (coverage.netlist_sha256,),
        }
        if coverage.source_path is None:
            message_detail = "no electrical requirements source is configured"
        else:
            message_detail = (
                "the configured electrical requirements do not name this exact ordered pair"
            )
        observations: list[str] = []
        if paths:
            observations.append(f"visible local resistor pull-up paths ({', '.join(paths)})")
        if array_hints:
            observations.append(
                "fitted resistor-array pins touch the I2C signal and recognized positive rail "
                f"nets ({'; '.join(array_evidence)}); native net assignments do not reveal the "
                "array's internal channel wiring"
            )
        next_action = (
            "Review the array pinout and author exact per-line rail, channel, and resistance "
            "coverage, or record an explicit not-applicable decision when the pull-ups are "
            "outside this schematic scope."
            if array_hints
            else "Review and author the expected per-line rail and resistance ranges, or record "
            "an explicit not-applicable decision when the pull-ups are outside this schematic "
            "scope."
        )
        review_limit = (
            "This REVIEW does not establish the array's internal connections, voltage "
            "compatibility, pull-up adequacy, or physical continuity."
            if array_hints
            else "This REVIEW does not establish voltage compatibility, pull-up adequacy, or "
            "physical continuity."
        )
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=(f"SDA {bus.sda_net} / SCL {bus.scl_net}: pull-up requirement coverage"),
                message=(
                    f"Current I2C endpoint pins ({', '.join(endpoint_pins)}) have "
                    f"{'; '.join(observations)}, but {message_detail}. {next_action} "
                    f"{review_limit}"
                ),
                evidence=evidence,
            )
        )
    return tuple(candidates)


def _i2c_endpoint_pins(observed: NetlistContract, sda_net: str, scl_net: str) -> tuple[str, ...]:
    """Return U/IC pins assigned to the exact ordered bus pair."""
    expected_pair = (sda_net.casefold(), scl_net.casefold())
    pins = {
        pin
        for responder in unmapped_i2c_responders(observed, None)
        for sda, scl in responder.signal_pairs
        if (sda.casefold(), scl.casefold()) == expected_pair
        for pin in (*responder.sda_pins, *responder.scl_pins)
    }
    return tuple(
        sorted(
            pins,
            key=lambda item: (item.casefold(), item),
        )
    )
