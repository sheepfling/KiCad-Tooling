"""Source-bound review prompts for footprint-only connector power contacts."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .connector_inventory_scope import footprint_only_connector_inventory_entries
from .connector_return_pins import unconnected_generic_power_input_connector_pins
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

_RULE_ID: DesignLintRuleId = "connector.footprint_only_unconnected_power_input"


def unconnected_footprint_only_power_input_candidates(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
    *,
    netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Review open power-input pins on exact, undeclared footprint candidates.

    Footprint identity expands only this narrowly scoped review prompt. It does
    not broaden connector identity for other electrical checks or infer a
    required connection.
    """
    footprint_entries = footprint_only_connector_inventory_entries(
        observed,
        coverage,
        netlist_sha256=netlist_sha256,
    )
    if not footprint_entries:
        return ()
    entries_by_reference = {entry.reference.casefold(): entry for entry in footprint_entries}

    pins = unconnected_generic_power_input_connector_pins(
        observed,
        tuple(entry.reference for entry in footprint_entries),
    )
    findings: list[Candidate] = []
    for pin in pins:
        reference = pin.pin.rsplit(".", 1)[0]
        entry = entries_by_reference.get(reference.casefold())
        if entry is None or entry.footprint_candidate_evidence is None:
            continue
        footprint = entry.footprint_candidate_evidence
        evidence = {
            pin.pin: (),
            "symbol": (pin.symbol,),
            "pin_electrical_type": (pin.electrical_type,),
            "candidate_footprint": (f"{footprint.library}:{footprint.footprint}",),
            "connector_coverage_status": (entry.status,),
        }
        if pin.function is not None:
            evidence["native_pin_function"] = (pin.function,)
        findings.append(
            Candidate(
                rule_id=_RULE_ID,
                subject=f"{pin.pin}: open power-input pin on footprint-only connector candidate",
                message=(
                    "The current inventory marks this custom-symbol component as a candidate from its "
                    "exact standard connector or terminal-block footprint. KiCad classifies the "
                    "unassigned pin as a generic power input. Review the external pinout to decide "
                    "whether the contact is intentionally open or should be assigned. Footprint "
                    "identity and electrical type do not establish that a connection is required."
                ),
                evidence=evidence,
            )
        )
    return tuple(sorted(findings, key=lambda item: (item.subject.casefold(), item.subject)))
