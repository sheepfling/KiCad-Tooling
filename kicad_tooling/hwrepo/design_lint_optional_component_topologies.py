"""Opt-in component topology screens and their deterministic dispatch order."""

from collections.abc import Callable, Collection

from .design_lint_antiparallel_diodes import antiparallel_diode_candidates
from .design_lint_fuse_low_resistance_bypass import fuse_low_resistance_bypass_candidates
from .design_lint_fuse_zero_ohm_bypass import fuse_zero_ohm_bypass_candidates
from .design_lint_opposed_polarized_capacitors import opposed_capacitor_candidates
from .design_lint_opposed_series_diodes import opposed_series_diode_candidates
from .design_lint_parallel_fuses import parallel_fuse_candidates
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract

_SCREENS: tuple[
    tuple[DesignLintRuleId, Callable[[NetlistContract], tuple[Candidate, ...]]], ...
] = (
    ("component.opposed_series_diodes", opposed_series_diode_candidates),
    ("component.antiparallel_diodes", antiparallel_diode_candidates),
    ("component.opposed_polarized_capacitors", opposed_capacitor_candidates),
    ("component.parallel_fuses", parallel_fuse_candidates),
    ("component.fuse_low_resistance_bypass", fuse_low_resistance_bypass_candidates),
    ("component.fuse_zero_ohm_bypass", fuse_zero_ohm_bypass_candidates),
)


def selected_component_topology_rules(overrides: Collection[str]) -> frozenset[DesignLintRuleId]:
    """Select only explicitly configured screens, including visible off decisions."""
    return frozenset(rule for rule, _ in _SCREENS if rule in overrides)


def optional_component_topology_candidates(
    observed: NetlistContract, selected: frozenset[DesignLintRuleId]
) -> tuple[Candidate, ...]:
    """Run configured screens in stable order."""
    return tuple(
        candidate for rule, screen in _SCREENS if rule in selected for candidate in screen(observed)
    )
