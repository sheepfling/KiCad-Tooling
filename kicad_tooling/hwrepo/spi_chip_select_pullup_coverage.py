"""Prompt when visible SPI chip-select pull-ups lack exact authored coverage."""

from __future__ import annotations

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .resistor_paths import VisibleResistorPath, visible_resistor_pullups
from .spi_bias_heuristics import active_low_spi_chip_select_inputs
from .spi_chip_select_bias_models import SpiChipSelectPullupRequirement
from .spi_participants import SpiRosterContext

RULE_ID: DesignLintRuleId = "bus.spi_chip_select_pullup_contract_coverage"


def _path_text(path: VisibleResistorPath) -> str:
    return f"{' + '.join(path.references)}={path.resistance_ohms:.6g}Ω to {path.rail_net}"


def _matches_requirement(
    requirement: SpiChipSelectPullupRequirement,
    *,
    signal_net: str,
    endpoint_pins: tuple[str, ...],
    path: VisibleResistorPath,
) -> bool:
    return (
        requirement.signal_net.casefold() == signal_net.casefold()
        and {pin.casefold() for pin in requirement.endpoint_pins}
        == {pin.casefold() for pin in endpoint_pins}
        and tuple(ref.casefold() for ref in requirement.resistor_references)
        == tuple(ref.casefold() for ref in path.references)
        and requirement.rail_net.casefold() == path.rail_net.casefold()
        and requirement.minimum_resistance_ohms
        <= path.resistance_ohms
        <= requirement.maximum_resistance_ohms
    )


def _coverage_state(
    roster: SpiRosterContext,
) -> tuple[str, str | None, tuple[SpiChipSelectPullupRequirement, ...]]:
    if roster.state == "not_applicable":
        return "NOT_APPLICABLE", None, ()
    if roster.state == "pending":
        return "PENDING", "the project SPI review is pending", ()
    if roster.state != "required" or roster.analysis is None:
        return "NOT_CONFIGURED", "no project-authored SPI roster is configured", ()

    coverage = roster.analysis.chip_select_pullups
    if coverage is None:
        return (
            "NOT_CONFIGURED",
            "the project SPI contract has no chip-select pull-up requirements",
            (),
        )
    if isinstance(coverage, AnalysisPending):
        return "PENDING", coverage.reason, ()
    if isinstance(coverage, AnalysisNotApplicable):
        return "NOT_APPLICABLE", None, ()
    return "REQUIRED", None, coverage.requirements


def spi_chip_select_pullup_contract_coverage_candidates(
    observed: NetlistContract,
    roster: SpiRosterContext | None,
    netlist_sha256: str | None,
) -> tuple[Candidate, ...]:
    """Review visible paths whose endpoint, resistor, rail, or value is uncovered.

    The bounded 1 kΩ–100 kΩ path recognizer is an applicability hint. It does
    not establish that an external pull-up is required or electrically correct.
    A project-authored requirement can name the complete active-low endpoint
    set, ordered resistor chain, rail, and acceptable nominal resistance range.
    """
    if netlist_sha256 is None:
        return ()
    context = roster or SpiRosterContext(state="not_configured")
    state, state_detail, requirements = _coverage_state(context)
    if state in {"NOT_APPLICABLE", "BLOCKED"}:
        return ()

    visible_paths = {
        net.casefold(): paths
        for net, paths in visible_resistor_pullups(observed, include_device_r_symbol=True).items()
    }
    candidates: list[Candidate] = []
    for select in active_low_spi_chip_select_inputs(observed):
        paths = visible_paths.get(select.net.casefold(), ())
        uncovered = tuple(
            path
            for path in paths
            if not any(
                _matches_requirement(
                    requirement,
                    signal_net=select.net,
                    endpoint_pins=select.pins,
                    path=path,
                )
                for requirement in requirements
            )
        )
        if not uncovered:
            continue

        requirements_for_net = tuple(
            requirement
            for requirement in requirements
            if requirement.signal_net.casefold() == select.net.casefold()
        )
        if state_detail is not None:
            detail = state_detail
        elif not requirements_for_net:
            detail = "no exact authored requirement covers this signal net and endpoint set"
        else:
            detail = (
                "the authored endpoint pins, resistor references, rail, or resistance range "
                "does not match the visible path"
            )

        path_evidence = tuple(_path_text(path) for path in paths)
        expected_evidence = tuple(
            sorted(
                (
                    f"pins={','.join(requirement.endpoint_pins)}; "
                    f"path={' + '.join(requirement.resistor_references)}; "
                    f"rail={requirement.rail_net}; "
                    f"range={requirement.minimum_resistance_ohms:.6g}–"
                    f"{requirement.maximum_resistance_ohms:.6g}Ω"
                )
                for requirement in requirements_for_net
            )
        )
        evidence = {
            "signal_net": (select.net,),
            "active_low_chip_select_pins": select.pins,
            "visible_pullup_paths": path_evidence,
            "uncovered_pullup_paths": tuple(_path_text(path) for path in uncovered),
            "authored_pullup_requirements": expected_evidence,
            "spi_requirements_status": (state,),
            "electrical_requirements_path": (context.source_path or "not-configured",),
            "electrical_requirements_sha256": (context.source_sha256 or "not-available",),
            "native_netlist_sha256": (netlist_sha256,),
        }
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=f"{select.net}: SPI chip-select pull-up requirement coverage",
                message=(
                    f"Active-low SPI input pins {', '.join(select.pins)} have visible fitted "
                    f"pull-up path(s) {', '.join(_path_text(path) for path in uncovered)}, but "
                    f"{detail}. Review the complete endpoint set, resistor chain, rail, and "
                    "acceptable resistance range, or record an explicit not-applicable decision. "
                    "This REVIEW does not establish that an external pull-up is required, "
                    "value-correct, or physically continuous."
                ),
                evidence=evidence,
            )
        )
    return tuple(candidates)
