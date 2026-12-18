"""Native thermal-via layer controls shared by the pinned fixture lane."""

from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from kicad_tooling.hwrepo.pcb_thermal_via_models import PcbThermalViaMap


def check_native_layer_dimensions(
    authored: PcbThermalViaMap,
    evidence: PcbGeometrySourceEvidence,
    netlist: NetlistContract,
    netlist_sha256: str,
    expected_status: str,
) -> None:
    """Require native layer widths and exercise the exact annular boundary."""
    layer_map = authored.model_copy(
        update={
            "requirements": (
                authored.requirements[0].model_copy(
                    update={
                        "require_layer_specific_via_dimensions": True,
                        "minimum_via_annular_ring_um": 150,
                    }
                ),
            )
        }
    )
    report = pcb_thermal_via_coverage(
        layer_map,
        evidence=evidence,
        netlist_sha256=netlist_sha256,
        netlist=netlist,
        mode="review",
    )
    assert report.status == expected_status
    assert all(via.layer_widths for via in report.entries[0].vias if via.counted)
