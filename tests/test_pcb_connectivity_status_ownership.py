"""Shared owner for native PCB connectivity freshness status."""

from __future__ import annotations

from typing import get_type_hints

from kicad_tooling.hwrepo import product_harness_observations
from kicad_tooling.hwrepo.pcb_connectivity_evidence import PcbConnectivityEvidence
from kicad_tooling.hwrepo.pcb_connectivity_status import PcbConnectivityEvidenceStatus
from kicad_tooling.hwrepo.pcb_return_path_view_models import PcbReturnPathViewReport
from kicad_tooling.hwrepo.power_tree_pcb_overlay import PowerTreePcbOverlay
from kicad_tooling.hwrepo.power_tree_view_models import PowerTreeViewReport


def test_native_status_fields_use_the_shared_connectivity_contract() -> None:
    assert get_type_hints(PcbConnectivityEvidence)["native_status"] is (
        PcbConnectivityEvidenceStatus
    )
    assert get_type_hints(PowerTreePcbOverlay)["native_status"] is (PcbConnectivityEvidenceStatus)
    assert get_type_hints(PowerTreeViewReport)["pcb_native_status"] is (
        PcbConnectivityEvidenceStatus
    )
    assert get_type_hints(PcbReturnPathViewReport)["native_status"] is (
        PcbConnectivityEvidenceStatus
    )
    assert get_type_hints(product_harness_observations._ReceiptContext)["native_status"] == (
        PcbConnectivityEvidenceStatus | None
    )
