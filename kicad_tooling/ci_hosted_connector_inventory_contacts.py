"""Native contract for review-only connector-inventory footprint families."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from .hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
)
from .hwrepo.netlist_contract_models import NetlistContract

REVIEW_ONLY_CONTACT_FOOTPRINTS: Mapping[str, str] = MappingProxyType(
    {
        "BAT1": "Battery:BatteryHolder_Keystone_3034_1x20mm",
        "DS1": "Display:AG12864E",
        "JP1": "Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm",
        "U9": ("Socket:DIP_Socket-14_W4.3mm_W5.08mm_W7.62mm_W10.16mm_W10.9mm_3M_214-3339-00-0602J"),
    }
)


def footprint_presence_script() -> str:
    """Return exact standard-library footprint checks for pinned containers."""
    commands = tuple(
        f'test -f "/usr/share/kicad/footprints/{footprint.split(":", 1)[0]}.pretty/'
        f'{footprint.split(":", 1)[1]}.kicad_mod"'
        for footprint in REVIEW_ONLY_CONTACT_FOOTPRINTS.values()
    )
    return "\n".join(commands) + "\n"


def reviewed_local_contact_components() -> tuple[ConnectorInterfaceReview, ...]:
    """Provide explicit valid-control dispositions for local synthetic contacts."""
    return tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="not_applicable",
            basis=f"Synthetic {reference} was reviewed as a local contact component",
        )
        for reference in REVIEW_ONLY_CONTACT_FOOTPRINTS
    )


def validate_contact_family_native_evidence(
    case: str,
    observed: NetlistContract,
    coverage: ConnectorCoverageReport,
) -> None:
    """Require exact native footprint identities and fault/control dispositions."""
    observed_footprints = {
        reference: component.footprint
        for reference, component in observed.components.items()
        if reference in REVIEW_ONLY_CONTACT_FOOTPRINTS
    }
    if observed_footprints != dict(REVIEW_ONLY_CONTACT_FOOTPRINTS):
        raise ValueError("Native netlist did not retain review-only contact footprint identities")

    entries = {entry.reference: entry for entry in coverage.entries}
    if not set(REVIEW_ONLY_CONTACT_FOOTPRINTS) <= entries.keys():
        raise ValueError("Native coverage omitted one or more review-only contact components")
    for reference, footprint in REVIEW_ONLY_CONTACT_FOOTPRINTS.items():
        evidence = entries[reference].footprint_candidate_evidence
        if evidence is None or f"{evidence.library}:{evidence.footprint}" != footprint:
            raise ValueError(f"Native coverage omitted exact footprint evidence for {reference}")

    expected_status = "UNDECLARED" if case == "fault" else "NOT_APPLICABLE"
    observed_statuses = {
        reference: entries[reference].status for reference in REVIEW_ONLY_CONTACT_FOOTPRINTS
    }
    if observed_statuses != dict.fromkeys(REVIEW_ONLY_CONTACT_FOOTPRINTS, expected_status):
        raise ValueError(
            f"Native contact footprint {case} dispositions differ: {observed_statuses}"
        )


def validate_open_passive_connector_inventory_pins(
    case: str,
    coverage: ConnectorCoverageReport,
) -> tuple[str, ...]:
    """Require pin-local open-passive evidence for the standard connector fault."""
    if case != "fault":
        return ()
    u7_entry = next(entry for entry in coverage.entries if entry.reference == "U7")
    observed = tuple(
        (pin.component_pin, pin.symbol_function, pin.electrical_type, pin.nets)
        for pin in u7_entry.unreviewed_component_pin_evidence
    )
    expected = (
        ("U7.1", "Pin_1", "passive", ()),
        ("U7.2", "Pin_2", "passive", ()),
    )
    if observed != expected:
        raise ValueError("Native connector inventory lost U7's open passive pin evidence")
    return tuple(pin[0] for pin in observed)
