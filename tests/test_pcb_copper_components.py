"""Pure contracts for the retained PCB copper-component route."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbPadConnectivityObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_copper_components import copper_components_for_pads


@pytest.mark.pcb_lint
def test_copper_component_selection_names_and_freezes_pad_index() -> None:
    snapshot = PcbConnectivitySnapshot(
        schema_version="3",
        board_sha256="0" * 64,
        kicad_version="9.0.2",
        image="test-native-image",
        probe_sha256="1" * 64,
        zones_refilled=False,
        pads=(
            PcbPadConnectivityObservation(
                pad="U1.1",
                net="GND",
                footprint="Connector_Generic:Conn_01x01",
                dnp=False,
                connected_pads=("U1.1",),
                connected_zones=(),
                connected_islands=(),
                connected_vias=(),
            ),
        ),
        net_ties=(),
        zones=(),
        vias=(),
    )

    selection = copper_components_for_pads(snapshot, ("U1.1",))

    assert len(selection.components) == 1
    component_id = selection.components[0].id
    assert selection.component_id_by_casefolded_pad == {"u1.1": component_id}
    with pytest.raises(TypeError):
        selection.component_id_by_casefolded_pad["u1.1"] = "other-group"
