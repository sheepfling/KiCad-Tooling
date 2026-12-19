"""Synthetic combined connector and fuse netlist for surface tests."""

from xml.etree import ElementTree as ET

from tests.test_connector_contact_ratings import native_netlist_xml


def coordinated_netlist_xml() -> str:
    root = ET.fromstring(native_netlist_xml())
    component = ET.SubElement(root.find("components"), "comp", ref="F1")
    ET.SubElement(component, "value").text = "Fuse"
    ET.SubElement(component, "footprint").text = "Fuse:Test"
    fields = ET.SubElement(component, "fields")
    ET.SubElement(fields, "field", name="PART_ID").text = "FUSE-32V"
    ET.SubElement(component, "libsource", lib="Device", part="Fuse")
    unit = ET.SubElement(ET.SubElement(component, "units"), "unit", name="A")
    pins = ET.SubElement(unit, "pins")
    for number in ("1", "2"):
        ET.SubElement(pins, "pin", num=number)
    part = ET.SubElement(root.find("libparts"), "libpart", lib="Device", part="Fuse")
    table = ET.SubElement(part, "pins")
    for number in ("1", "2"):
        ET.SubElement(table, "pin", num=number, name="~", type="passive")
    nets = root.find("nets")
    for net in nets:
        if net.attrib["name"] == "VBUS":
            net.set("name", "FUSED")
            ET.SubElement(net, "node", ref="F1", pin="2")
    net = ET.SubElement(nets, "net", name="VIN")
    ET.SubElement(net, "node", ref="F1", pin="1")
    return ET.tostring(root, encoding="unicode")
