"""Synthetic source-bound component peer power assignment support."""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from typing import TypedDict

from kicad_tooling.hwrepo.component_peer_pin_scan import PeerPowerPinAssignmentDivergence
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_component_peer_candidate_evidence import (
    PeerPowerPinDivergenceCandidate,
    PeerPowerPinDivergenceEvidence,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ContractCoachReport,
    DesignLintPolicy,
    DesignLintReport,
    NetlistContract,
)

RULE_ID = "component.peer_power_pin_assignment_divergence"


def peer_return_divergence_candidate(
    assignments: Mapping[str, tuple[str, ...]],
) -> PeerPowerPinDivergenceCandidate:
    """Build a typed synthetic peer-return finding for duplicate suppression tests."""
    pin_numbers = {pin.rsplit(".", maxsplit=1)[-1] for pin in assignments}
    if len(pin_numbers) != 1:
        raise ValueError("Synthetic peer-return assignments must share one pin number")
    (pin_number,) = pin_numbers
    source = PeerPowerPinDivergenceEvidence(
        PeerPowerPinAssignmentDivergence(
            symbol="Synthetic:RepeatedPeer",
            pin_number=pin_number,
            function="GND",
            role="ground/return",
            assignments=assignments,
        )
    )
    return PeerPowerPinDivergenceCandidate.from_source_evidence(
        source,
        subject=f"Repeated peer return pin {pin_number}",
        message="Synthetic typed component-peer return review",
    )


def untyped_peer_return_candidate(evidence: Mapping[str, tuple[str, ...]]) -> Candidate:
    """Build a legacy-shaped candidate to prove map-only evidence is ignored."""
    return Candidate(
        rule_id=RULE_ID,
        subject="Synthetic untyped peer-return finding",
        message="Synthetic generic map evidence",
        evidence={"peer_role": ("ground/return",), **evidence},
    )


class PeerPowerNetlistOverrides(TypedDict, total=False):
    """Optional inputs accepted by the synthetic peer-power netlist."""

    references: tuple[str, ...]
    symbols: dict[str, str]
    part_ids: dict[str, str]
    values: dict[str, str]
    footprints: dict[str, str]
    supply_nets: tuple[str | None, ...]
    return_nets: tuple[str | None, ...]
    pin_functions: dict[str, tuple[str, str]]
    pin_types: dict[str, tuple[str, str]]
    incomplete_inventory: tuple[str, ...]
    ambiguous_pins: tuple[str, ...]
    dnp: tuple[str, ...]


def peer_power_netlist(
    *,
    references: tuple[str, ...] = ("U1", "U2"),
    symbols: Mapping[str, str] | None = None,
    part_ids: Mapping[str, str] | None = None,
    values: Mapping[str, str] | None = None,
    footprints: Mapping[str, str] | None = None,
    supply_nets: tuple[str | None, ...] = ("+3V3", "+5V"),
    return_nets: tuple[str | None, ...] = ("GND", "AGND"),
    pin_functions: Mapping[str, tuple[str, str]] | None = None,
    pin_types: Mapping[str, tuple[str, str]] | None = None,
    incomplete_inventory: tuple[str, ...] = (),
    ambiguous_pins: tuple[str, ...] = (),
    dnp: tuple[str, ...] = (),
) -> NetlistContract:
    if len(references) != len(supply_nets) or len(references) != len(return_nets):
        raise ValueError("Each component needs one supply and return assignment")
    symbols = symbols or {
        reference: f"Synthetic:PowerModuleAlias{index}"
        for index, reference in enumerate(references, start=1)
    }
    part_ids = part_ids or {}
    values = values or {}
    footprints = footprints or {}
    pin_functions = pin_functions or {reference: ("VDD", "GND") for reference in references}
    pin_types = pin_types or {reference: ("power_in", "power_in") for reference in references}
    components = {
        reference: ComponentContract(
            value=values.get(reference, "Synthetic power module"),
            footprint=footprints.get(reference, "Package:SyntheticPower"),
            part_id=part_ids.get(reference),
        )
        for reference in references
    }
    nets: dict[str, tuple[str, ...]] = {}
    for reference, supply_net, return_net in zip(references, supply_nets, return_nets, strict=True):
        for pin_number, net in (("1", supply_net), ("2", return_net)):
            pin = f"{reference}.{pin_number}"
            if net is not None:
                nets[net] = (*nets.get(net, ()), pin)
            if pin in ambiguous_pins:
                nets[f"ALSO_{pin}"] = (pin,)
    return NetlistContract(
        components=components,
        nets=nets,
        dnp_components=dnp,
        component_symbols=symbols,
        component_pin_numbers={
            reference: ("1", "2")
            for reference in references
            if reference not in incomplete_inventory
        },
        pin_functions={
            f"{reference}.{pin_number}": function
            for reference in references
            for pin_number, function in enumerate(pin_functions[reference], start=1)
        },
        pin_electrical_types={
            f"{reference}.{pin_number}": electrical_type
            for reference in references
            for pin_number, electrical_type in enumerate(pin_types[reference], start=1)
        },
    )


def lint_report(
    observed: NetlistContract, policy: DesignLintPolicy | None = None
) -> DesignLintReport:
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-peer-power-pin-assignment",
        observed=observed,
        netlist_sha256=netlist_sha256,
    )
    return evaluate(coach.project_id, coach, policy or DesignLintPolicy())


def peer_pin_netlist_xml(
    observed: NetlistContract,
    *,
    preserve_contract_metadata: bool = False,
) -> str:
    """Serialize test evidence, optionally retaining absent contract metadata."""
    root = ET.Element("export")
    components = ET.SubElement(root, "components")
    libparts: dict[tuple[str, str], dict[str, tuple[str | None, str | None]]] = {}
    dnp_references = (
        {reference.casefold() for reference in observed.dnp_components}
        if preserve_contract_metadata
        else set()
    )
    for reference, component in sorted(observed.components.items()):
        library, part = observed.component_symbols[reference].split(":", maxsplit=1)
        entry = ET.SubElement(components, "comp", ref=reference)
        ET.SubElement(entry, "value").text = component.value
        ET.SubElement(entry, "footprint").text = component.footprint
        if reference.casefold() in dnp_references:
            ET.SubElement(entry, "property", name="dnp", value="true")
        if component.part_id is not None:
            fields = ET.SubElement(entry, "fields")
            ET.SubElement(fields, "field", name="PART_ID").text = component.part_id
        ET.SubElement(entry, "libsource", lib=library, part=part)
        pins = ET.SubElement(ET.SubElement(ET.SubElement(entry, "units"), "unit", name="A"), "pins")
        libpart = libparts.setdefault((library, part), {})
        for number in observed.component_pin_numbers[reference]:
            ET.SubElement(pins, "pin", num=number)
            pin = f"{reference}.{number}"
            function = observed.pin_functions.get(pin)
            electrical_type = observed.pin_electrical_types.get(pin)
            if not preserve_contract_metadata:
                function = function or number
                electrical_type = electrical_type or "passive"
            if function is not None or electrical_type is not None:
                libpart[number] = (function, electrical_type)

    libparts_element = ET.SubElement(root, "libparts")
    for (library, part), pins in sorted(libparts.items()):
        libpart = ET.SubElement(libparts_element, "libpart", lib=library, part=part)
        pin_elements = ET.SubElement(libpart, "pins")
        for number, (function, electrical_type) in sorted(pins.items()):
            attributes = {"num": number}
            if function is not None:
                attributes["name"] = function
            if electrical_type is not None:
                attributes["type"] = electrical_type
            ET.SubElement(pin_elements, "pin", **attributes)

    nets = ET.SubElement(root, "nets")
    canonical = {reference.casefold(): reference for reference in observed.components}
    for net_name, assignments in sorted(observed.nets.items()):
        net = ET.SubElement(nets, "net", name=net_name)
        for pin in assignments:
            reference, number = pin.rsplit(".", maxsplit=1)
            ET.SubElement(
                net, "node", ref=canonical.get(reference.casefold(), reference), pin=number
            )
    return ET.tostring(root, encoding="unicode")
