"""Synthetic native-netlist builders shared by connector peer parity cases."""

from __future__ import annotations


def numeric_peer_open_netlist_xml(*, fault: bool, part_id_alias: bool = False) -> str:
    """Return a minimal netlist with numeric connector contacts and one anchor."""
    references = ("J1", "J2", "J3") if part_id_alias else ("J1", "J2")
    parts = {
        reference: ("NumericPortB" if part_id_alias and reference == "J3" else "NumericPortA")
        for reference in references
    }
    component_rows = []
    for reference in references:
        part_id_field = (
            '<fields><field name="PART_ID">SYNTHETIC-NUMERIC-PEER</field></fields>'
            if part_id_alias
            else ""
        )
        component_rows.append(
            f'<comp ref="{reference}"><value>Generic port</value>'
            f"<footprint>Synthetic:Port</footprint>{part_id_field}"
            f'<libsource lib="Synthetic" part="{parts[reference]}"/></comp>'
        )
    pin_rows = (
        '<pin num="1" name="1" type="passive"/>'
        '<pin num="2" name="2" type="passive"/>'
        '<pin num="3" name="3" type="passive"/>'
    )
    part_rows = "".join(
        f'<libpart lib="Synthetic" part="{part}"><pins>{pin_rows}</pins></libpart>'
        for part in sorted(set(parts.values()))
    )
    assigned_targets = ("J1",) if fault else ("J1", "J2")
    if part_id_alias and not fault:
        assigned_targets = (*assigned_targets, "J3")
    net_rows = [
        '<net name="+5V">'
        + "".join(f'<node ref="{reference}" pin="1"/>' for reference in assigned_targets)
        + "</net>",
        '<net name="GND">'
        + "".join(f'<node ref="{reference}" pin="2"/>' for reference in references)
        + "</net>",
    ]
    net_rows.extend(
        f'<net name="PORT_{reference}"><node ref="{reference}" pin="3"/></net>'
        for reference in references
    )
    return (
        "<export><components>"
        + "".join(component_rows)
        + "</components><libparts>"
        + part_rows
        + "</libparts><nets>"
        + "".join(net_rows)
        + "</nets></export>"
    )
