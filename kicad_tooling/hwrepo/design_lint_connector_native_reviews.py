"""Coordinate opt-in connector reviews using native pin evidence."""

from .design_lint_cross_connector_voltage import cross_connector_voltage_candidates
from .design_lint_native_power_return import native_power_return_candidates
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract


def connector_native_reviews(
    observed: NetlistContract,
    references: tuple[str, ...],
    *,
    cross_voltage: bool,
    power_return: bool,
) -> tuple[Candidate, ...]:
    return (
        *(native_power_return_candidates(observed, references) if power_return else ()),
        *(cross_connector_voltage_candidates(observed, references) if cross_voltage else ()),
    )
