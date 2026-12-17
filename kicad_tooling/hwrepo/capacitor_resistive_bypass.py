"""Evaluate bounded resistor bridges around a verified capacitor path."""

from fractions import Fraction

from .capacitor_resistive_bypass_models import CapacitorResistiveBypass
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .resistor_chain_coverage import incomplete_resistor_bridges
from .resistor_chain_paths import resistor_chain_paths
from .resistor_parallel_chains import parallel_chain_result, parallel_resistor_chains
from .resistor_parallel_paths import direct_parallel_resistance
from .resistor_tolerance import minimum_network_resistance


def capacitor_resistive_bypass_check(
    observed: NetlistContract,
    base: str,
    name: str,
    nets: tuple[str, str],
    screen: CapacitorResistiveBypass,
    excluded: frozenset[str],
    evidence_matches: bool,
) -> ElectricalCheck:
    if not evidence_matches:
        return ElectricalCheck(
            id=f"{base}/{name}",
            status="NOT_APPLICABLE",
            detail="Resistive bypass was not screened because mapped native evidence differs.",
        )
    if screen.include_parallel_chains:
        result = parallel_resistor_chains(observed, nets, screen.maximum_parts, excluded)
        status, detail = parallel_chain_result(
            result,
            screen.maximum_resistance_ohm,
            screen.parallel_tolerance_fraction,
            observed=observed,
            nets=nets,
            tolerances=screen.resistor_tolerances,
            maximum_terminal_voltage_v=screen.maximum_terminal_voltage_v,
        )
        return ElectricalCheck(
            id=f"{base}/{name}", status=status, detail=detail + f". Basis: {screen.basis}."
        )
    if screen.include_parallel_direct:
        equivalent, references, uncertain = direct_parallel_resistance(observed, nets, excluded)
        equivalent = minimum_network_resistance(equivalent, screen.parallel_tolerance_fraction)
        failed = equivalent is not None and equivalent <= Fraction(
            str(screen.maximum_resistance_ohm)
        )
        status = "FAIL" if failed else "NOT_RUN" if uncertain else "PASS"
        return ElectricalCheck(
            id=f"{base}/{name}",
            status=status,
            detail=(
                f"Direct parallel resistance: {float(equivalent):g} ohm ({', '.join(references)})"
                if equivalent is not None
                else "No known direct resistor bridge"
            )
            + (f"; uncertain: {', '.join(uncertain)}" if uncertain else "")
            + f". Basis: {screen.basis}.",
        )
    paths = resistor_chain_paths(
        observed,
        nets,
        screen.maximum_parts,
        screen.maximum_resistance_ohm,
        excluded_references=excluded,
    )
    known = tuple(path for path in paths if path.resistance is not None)
    unknown = tuple(path for path in paths if path.resistance is None)
    descriptions = [
        f"{' → '.join(path.references)} ({float(path.resistance):g} ohm)"
        for path in known
        if path.resistance is not None
    ]
    descriptions.extend(f"{' → '.join(path.references)} (unknown resistance)" for path in unknown)
    incomplete = incomplete_resistor_bridges(
        observed, nets, screen.maximum_parts, screen.maximum_resistance_ohm, excluded
    )
    if incomplete:
        descriptions.append(f"incomplete native evidence: {', '.join(incomplete)}")
    return ElectricalCheck(
        id=f"{base}/{name}",
        status="FAIL" if known else "NOT_RUN" if unknown or incomplete else "PASS",
        detail=(
            f"Possible resistive bypass: {'; '.join(descriptions)}. Basis: {screen.basis}."
            if descriptions
            else f"No bounded fitted resistor bypass found. Basis: {screen.basis}."
        ),
    )
