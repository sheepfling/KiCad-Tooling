"""Synthetic native-netlist evidence for cross-interface VBUS gate tests."""

from __future__ import annotations

from xml.etree import ElementTree as ET


def cross_interface_vbus_netlist_xml(scenario: str) -> bytes:
    """Serialize a split VBUS fault or common-net control across three interfaces."""
    supply_names = {
        "three-interface-vbus-split-fault": (
            "USB_VBUS_IN",
            "SERIAL_VBUS_IN",
            "RS485_VBUS_IN",
        ),
        "three-interface-vbus-common-control": ("COMMON_VBUS",) * 3,
    }
    try:
        (usb_net, serial_net, rs485_net) = supply_names[scenario]
    except KeyError as error:
        raise ValueError(f"unsupported cross-interface VBUS scenario: {scenario}") from error

    interfaces = (
        ("J1", "USBPort", "USB_VBUS"),
        ("J2", "SerialPort", "SERIAL_VBUS"),
        ("J3", "RS485Port", "RS485_VBUS"),
    )
    export = ET.Element("export")
    components = ET.SubElement(export, "components")
    libparts = ET.SubElement(export, "libparts")
    for _, part, function in interfaces:
        libpart = ET.SubElement(libparts, "libpart", lib="Synthetic", part=part)
        pins = ET.SubElement(libpart, "pins")
        ET.SubElement(pins, "pin", num="1", name=function, type="power_in")
        ET.SubElement(pins, "pin", num="2", name="GND", type="passive")

    for reference, part, _ in interfaces:
        component = ET.SubElement(components, "comp", ref=reference)
        ET.SubElement(component, "value").text = f"Synthetic {part} connector"
        ET.SubElement(component, "footprint").text = f"Synthetic:{part}"
        ET.SubElement(component, "libsource", lib="Synthetic", part=part)

    nets = ET.SubElement(export, "nets")
    supply_nets = (
        (
            (usb_net, (("J1", "1"),)),
            (serial_net, (("J2", "1"),)),
            (rs485_net, (("J3", "1"),)),
        )
        if scenario == "three-interface-vbus-split-fault"
        else (("COMMON_VBUS", tuple((reference, "1") for reference, _, _ in interfaces)),)
    )
    for code, (name, members) in enumerate(
        (
            *supply_nets,
            ("COMMON_RETURN", tuple((reference, "2") for reference, _, _ in interfaces)),
        ),
        start=1,
    ):
        net = ET.SubElement(nets, "net", code=str(code), name=name)
        for reference, pin in members:
            ET.SubElement(net, "node", ref=reference, pin=pin)

    ET.indent(export, space="  ")
    return ET.tostring(export, encoding="utf-8", xml_declaration=True)
