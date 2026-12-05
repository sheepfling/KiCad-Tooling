"""Prompt when visible I2C pull-ups lack an exact bus requirement."""

from __future__ import annotations

from dataclasses import dataclass, field

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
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
        if not paths:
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
        evidence = {
            "ordered_bus_nets": (f"SDA={bus.sda_net}", f"SCL={bus.scl_net}"),
            "visible_pullup_lines": visible_lines,
            "visible_pullup_paths": paths,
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
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=(f"SDA {bus.sda_net} / SCL {bus.scl_net}: pull-up requirement coverage"),
                message=(
                    f"Current I2C endpoint pins ({', '.join(endpoint_pins)}) have visible local "
                    f"pull-up paths ({', '.join(paths)}), but {message_detail}. Review and "
                    "author the expected per-line rail and resistance ranges, or record an "
                    "explicit not-applicable decision when the pull-ups are outside this "
                    "schematic scope. This REVIEW does not establish voltage compatibility, "
                    "pull-up adequacy, or physical continuity."
                ),
                evidence=evidence,
            )
        )
    return tuple(candidates)
