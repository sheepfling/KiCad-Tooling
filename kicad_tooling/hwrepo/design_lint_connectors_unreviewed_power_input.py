"""Review assigned connector power-input pins missing from the authored pinout."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.unreviewed_power_input_assignment"
REVIEWABLE_ENTRY_STATUSES = frozenset({"UNDECLARED", "INCOMPLETE"})


def unreviewed_connected_power_input_candidates(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
    native_netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Prompt when an inventoried connector power input has a net but no pinout disposition."""
    if coverage is None or coverage.inventory_review_basis is None or native_netlist_sha256 is None:
        return ()

    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    observed_nets_by_pin: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            observed_nets_by_pin.setdefault(pin.casefold(), set()).add(net)

    candidates: list[Candidate] = []
    for entry in sorted(
        coverage.entries, key=lambda item: (item.reference.casefold(), item.reference)
    ):
        if (
            entry.status not in REVIEWABLE_ENTRY_STATUSES
            or entry.reference.casefold() in dnp_references
        ):
            continue
        unaccounted = {number.casefold() for number in entry.component_pins_unaccounted}
        for pin in entry.unreviewed_component_pin_evidence:
            reference, separator, pin_number = pin.component_pin.rpartition(".")
            native_pin = pin.component_pin.casefold()
            if (
                not separator
                or reference.casefold() != entry.reference.casefold()
                or pin_number.casefold() not in unaccounted
                or pin.electrical_type is None
                or pin.electrical_type.strip().casefold() != "power_in"
                or not pin.nets
                or observed.pin_electrical_types.get(pin.component_pin, "").strip().casefold()
                != "power_in"
                or tuple(sorted(observed_nets_by_pin.get(native_pin, ()))) != pin.nets
            ):
                continue

            candidates.append(
                Candidate(
                    rule_id=RULE_ID,
                    subject=(
                        f"{pin.component_pin}: assigned native power-input contact is not in "
                        "connector review"
                    ),
                    message=(
                        f"KiCad classifies this connector contact as power_in and assigns it to "
                        f"{', '.join(pin.nets)}, but the project-owned connector review leaves "
                        "the pin unaccounted. Review the approved pinout and record its role, or "
                        "a reason that it is outside the interface. The native electrical type "
                        "does not establish power direction, rail identity, or a required shared "
                        "connection, and schematic net assignment does not prove PCB continuity."
                    ),
                    evidence={
                        "connector_reference": (entry.reference,),
                        "component_pin": (pin.component_pin,),
                        "native_electrical_type": ("power_in",),
                        "native_symbol_function": (pin.symbol_function or "<unnamed>",),
                        "assigned_nets": pin.nets,
                        "connector_review_status": (entry.status,),
                        "connector_inventory_review_basis": (coverage.inventory_review_basis,),
                        "interface_catalog_path": (
                            coverage.interface_catalog_path or "not-available",
                        ),
                        "interface_catalog_sha256": (
                            coverage.interface_catalog_sha256 or "not-available",
                        ),
                        "native_netlist_sha256": (native_netlist_sha256,),
                    },
                )
            )
    return tuple(candidates)
