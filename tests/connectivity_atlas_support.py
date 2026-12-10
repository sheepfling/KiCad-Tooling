"""Small saved native evidence fixture for connectivity atlas tests."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from tests.mcp_parity_support import parity_native_evidence


def add_native_atlas_summary(root: Path, island: Path) -> Path:
    """Give the parity native receipt a tiny connected and unconnected netlist."""
    native = parity_native_evidence(root, island)
    netlist = native.parent / "netlist.xml"
    content = netlist.read_text(encoding="utf-8")
    if "<nets/>" not in content:
        raise ValueError("Synthetic native netlist fixture has unexpected structure")
    content = content.replace(
        "<nets/>",
        '<nets><net name="SIGNAL"><node ref="R1" pin="1"/>'
        '<node ref="R2" pin="1"/></net>'
        '<net name="unconnected-(R1-Pad2)"><node ref="R1" pin="2"/></net>'
        '<net name="unconnected-(C1-Pad1)"><node ref="C1" pin="1"/></net></nets>',
    )
    netlist.write_text(content, encoding="utf-8")
    summary = read_model(native, ValidationSummary)
    artifacts = dict(summary.artifacts_sha256)
    artifacts["netlist.xml"] = digest(netlist)
    write_model(native, summary.model_copy(update={"artifacts_sha256": artifacts}))
    return native
