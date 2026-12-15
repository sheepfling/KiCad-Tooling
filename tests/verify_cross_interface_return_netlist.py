"""Synthetic native-netlist evidence for cross-interface return gate tests."""

from __future__ import annotations

from xml.etree import ElementTree as ET


def cross_interface_return_netlist_xml(scenario: str) -> bytes:
    """Serialize a return-domain split fault and a common-return control."""
    if scenario not in {
        "three-interface-return-split-fault",
        "three-interface-return-common-control",
    }:
        raise ValueError(f"unsupported cross-interface return scenario: {scenario}")

    interfaces = (
        ("J1", "USBPort", "D+", "USB_GND"),
        ("J2", "UARTPort", "TX", "UART_0V"),
        ("J3", "RS485Port", "A", "RS485_RETURN"),
    )
    export = ET.Element("export")
    components = ET.SubElement(export, "components")
    libparts = ET.SubElement(export, "libparts")
    for _, part, signal, _ in interfaces:
        libpart = ET.SubElement(libparts, "libpart", lib="Synthetic", part=part)
        pins = ET.SubElement(libpart, "pins")
        ET.SubElement(pins, "pin", num="1", name=signal, type="passive")
        ET.SubElement(pins, "pin", num="2", name="GND", type="passive")

    for reference, part, _, _ in interfaces:
        component = ET.SubElement(components, "comp", ref=reference)
        ET.SubElement(component, "value").text = f"Synthetic {part} interface"
        ET.SubElement(component, "footprint").text = f"Synthetic:{part}"
        ET.SubElement(component, "libsource", lib="Synthetic", part=part)

    nets = ET.SubElement(export, "nets")
    memberships = [(f"SIGNAL_{reference}", ((reference, "1"),)) for reference, *_ in interfaces]
    if scenario == "three-interface-return-split-fault":
        memberships.extend(
            (return_net, ((reference, "2"),)) for reference, _, _, return_net in interfaces
        )
    else:
        memberships.append(
            ("COMMON_RETURN", tuple((reference, "2") for reference, *_ in interfaces))
        )

    for code, (name, members) in enumerate(memberships, start=1):
        net = ET.SubElement(nets, "net", code=str(code), name=name)
        for reference, pin in members:
            ET.SubElement(net, "node", ref=reference, pin=pin)

    ET.indent(export, space="  ")
    return ET.tostring(export, encoding="utf-8", xml_declaration=True)
