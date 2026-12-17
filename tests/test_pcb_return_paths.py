"""Synthetic fault and valid-control coverage for PCB return-path evidence."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import (
    PcbConnectivitySnapshot,
    PcbTrackObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnPathsAnalysis,
)
from tests.design_lint_fixtures.pcb_return_paths import (
    BOARD,
    FOOTPRINT,
    IMAGE,
    PROBE,
    VERSION,
    checks_for,
    domain,
    endpoint,
    pad,
    snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_v3_requires_explicit_via_evidence_while_v2_remains_readable() -> None:
    pad_data = {
        "pad": "J1.7",
        "net": "0V_PWM",
        "footprint": FOOTPRINT,
        "dnp": False,
        "connected_pads": ("J1.7",),
        "connected_zones": (),
        "connected_islands": (),
    }
    snapshot_data = {
        "board_sha256": BOARD,
        "kicad_version": VERSION,
        "image": IMAGE,
        "probe_sha256": PROBE,
        "zones_refilled": True,
        "pads": (pad_data,),
        "net_ties": (),
        "zones": (),
    }
    with pytest.raises(ValidationError, match="requires an explicit via inventory"):
        PcbConnectivitySnapshot.model_validate(snapshot_data)

    with pytest.raises(ValidationError, match="requires explicit per-pad via evidence"):
        PcbConnectivitySnapshot.model_validate({**snapshot_data, "vias": ()})

    zone_data = {
        "uuid": "00000000-0000-0000-0000-000000000001",
        "layer": "F.Cu",
        "name": "",
        "net": "0V_PWM",
        "filled_island_count": 0,
    }
    with pytest.raises(ValidationError, match="requires explicit zone island-anchor evidence"):
        PcbConnectivitySnapshot.model_validate(
            {
                **snapshot_data,
                "pads": ({**pad_data, "connected_vias": ()},),
                "vias": (),
                "zones": (zone_data,),
            }
        )

    legacy = PcbConnectivitySnapshot.model_validate({**snapshot_data, "schema_version": "2"})
    assert legacy.schema_version == "2"
    assert legacy.vias == ()
    assert legacy.pads[0].connected_vias == ()


def test_v8_requires_exact_native_track_endpoint_contacts() -> None:
    first = pad("J1.7", connected=("J1.7", "J2.7"), positions_nm=((0, 0),))
    second = pad("J2.7", connected=("J1.7", "J2.7"), positions_nm=((10, 0),))
    track = PcbTrackObservation(
        uuid="00000000-0000-0000-0000-000000000010",
        net="0V_PWM",
        layer="F.Cu",
        width_nm=250_000,
        start_nm=(0, 0),
        end_nm=(10, 0),
        geometry_kind="segment",
        start_pads=("J1.7",),
        end_pads=("J2.7",),
        start_vias=(),
        end_vias=(),
        start_tracks=(),
        end_tracks=(),
    )
    arguments = {
        "schema_version": "8",
        "board_sha256": BOARD,
        "kicad_version": VERSION,
        "image": IMAGE,
        "probe_sha256": PROBE,
        "zones_refilled": True,
        "pads": (first, second),
        "net_ties": (),
        "zones": (),
        "vias": (),
        "access_probe_observations": (),
        "access_probe_requests_sha256": None,
        "tracks": (track,),
        "copper_layers": ("F.Cu", "B.Cu"),
    }
    observed = PcbConnectivitySnapshot(**arguments)
    assert observed.tracks[0].start_pads == ("J1.7",)
    assert observed.tracks[0].end_pads == ("J2.7",)
    assert observed.tracks[0].start_tracks == ()
    assert observed.tracks[0].end_tracks == ()

    legacy_track = PcbTrackObservation(
        uuid=track.uuid,
        net=track.net,
        layer=track.layer,
        width_nm=track.width_nm,
        start_nm=track.start_nm,
        end_nm=track.end_nm,
    )
    with pytest.raises(ValidationError, match="requires explicit track geometry"):
        PcbConnectivitySnapshot(**{**arguments, "tracks": (legacy_track,)})

    with pytest.raises(ValidationError, match="different net"):
        PcbConnectivitySnapshot(
            **{
                **arguments,
                "tracks": (track.model_copy(update={"net": "OTHER"}),),
            }
        )

    with pytest.raises(ValidationError, match="absent track"):
        PcbConnectivitySnapshot(
            **{
                **arguments,
                "tracks": (
                    track.model_copy(
                        update={"end_tracks": ("00000000-0000-0000-0000-000000000011",)}
                    ),
                ),
            }
        )

    neighbor = PcbTrackObservation(
        uuid="00000000-0000-0000-0000-000000000011",
        net="OTHER",
        layer="F.Cu",
        width_nm=250_000,
        start_nm=(10, 0),
        end_nm=(20, 0),
        geometry_kind="segment",
        start_pads=(),
        end_pads=(),
        start_vias=(),
        end_vias=(),
        start_tracks=(track.uuid,),
        end_tracks=(),
    )
    with pytest.raises(ValidationError, match="different net"):
        PcbConnectivitySnapshot(
            **{
                **arguments,
                "tracks": (
                    track.model_copy(update={"end_tracks": (neighbor.uuid,)}),
                    neighbor,
                ),
            }
        )


def test_direct_connector_returns_pass_only_when_native_copper_connects_exact_pads() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic direct common-return requirement",
        domains=(domain(),),
    )
    connected = snapshot(
        (
            pad("J1.7", connected=("J1.7", "J2.7")),
            pad("J2.7", connected=("J1.7", "J2.7")),
        )
    )
    result = checks_for(requirement, connected)
    assert result["pcb-return-paths/pwm-return/connectivity"].status == "PASS"
    assert all(row.status == "PASS" for row in result.values())

    disconnected = snapshot((pad("J1.7"), pad("J2.7")))
    failed = checks_for(requirement, disconnected)
    assert failed["pcb-return-paths/pwm-return/connectivity"].status == "FAIL"


@pytest.mark.parametrize(
    "isolated_pads",
    (("J4.7", "J4.9"), ("J4.9",)),
    ids=("whole-connector-island", "single-open-contact"),
)
def test_four_connector_return_contract_checks_both_contacts_on_every_port(
    isolated_pads: tuple[str, ...],
) -> None:
    endpoint_pads = tuple(
        f"J{reference}.{number}" for reference in range(1, 5) for number in ("7", "9")
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic four-port DB9 common-return requirement",
        domains=(
            domain(
                "four-port-db9-return",
                endpoints=tuple(endpoint(item) for item in endpoint_pads),
            ),
        ),
    )
    connected = snapshot(tuple(pad(item, connected=endpoint_pads) for item in endpoint_pads))
    control = checks_for(requirement, connected)
    assert control["pcb-return-paths/four-port-db9-return/connectivity"].status == "PASS"

    isolated = set(isolated_pads)
    groups = tuple(
        group
        for group in (
            tuple(item for item in endpoint_pads if item not in isolated),
            tuple(item for item in endpoint_pads if item in isolated),
        )
        if group
    )
    group_by_pad = {item: group for group in groups for item in group}
    disconnected = snapshot(
        tuple(pad(item, connected=group_by_pad[item]) for item in endpoint_pads)
    )
    fault = checks_for(requirement, disconnected)

    assert all(
        fault[f"pcb-return-paths/four-port-db9-return/pad/{item}"].status == "PASS"
        for item in endpoint_pads
    )
    connectivity = fault["pcb-return-paths/four-port-db9-return/connectivity"]
    assert connectivity.status == "FAIL"
    expected_island = ", ".join(isolated_pads)
    assert f"{expected_island} in copper group [{expected_island}]" in connectivity.detail


def test_connected_return_retains_stable_via_geometry_and_layer_transition() -> None:
    via_id = "d" * 64
    transition = PcbViaObservation(
        id=via_id,
        net="0V_PWM",
        x_nm=10_000_000,
        y_nm=5_000_000,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic common-return path across two copper layers",
        domains=(domain(),),
    )
    evidence = snapshot(
        (
            pad("J1.7", connected=("J1.7", "J2.7"), connected_vias=(via_id,)),
            pad("J2.7", connected=("J1.7", "J2.7"), connected_vias=(via_id,)),
        ),
        vias=(transition,),
    )

    check = checks_for(requirement, evidence)["pcb-return-paths/pwm-return/connectivity"]

    assert check.status == "PASS"
    assert via_id in check.detail
    assert "F.Cu to B.Cu" in check.detail
    assert "center=(10, 5) mm" in check.detail
    assert "no serial route inferred" in check.detail


def test_via_inventory_requires_existing_same_net_membership() -> None:
    via_id = "e" * 64
    via = PcbViaObservation(
        id=via_id,
        net="0V_PWM",
        x_nm=10,
        y_nm=20,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    with pytest.raises(ValidationError, match="via absent from the board"):
        snapshot((pad("J1.7", connected_vias=("f" * 64,)),), vias=(via,))
    with pytest.raises(ValidationError, match="different nets"):
        snapshot(
            (pad("J1.7", connected_vias=(via_id,)),),
            vias=(via.model_copy(update={"net": "OTHER"}),),
        )


def test_open_return_reports_via_only_in_first_endpoint_component() -> None:
    via_id = "a" * 64
    via = PcbViaObservation(
        id=via_id,
        net="0V_PWM",
        x_nm=10_000_000,
        y_nm=5_000_000,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic open alternate-layer return fault",
        domains=(domain(),),
    )
    evidence = snapshot(
        (pad("J1.7", connected_vias=(via_id,)), pad("J2.7")),
        vias=(via,),
    )

    check = checks_for(requirement, evidence)["pcb-return-paths/pwm-return/connectivity"]

    assert check.status == "FAIL"
    assert f"J1.7: via {via_id}" in check.detail
    assert "J2.7: no component vias observed" in check.detail


def test_board_pad_net_footprint_and_population_are_exact_requirements() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic connector mapping",
        domains=(domain(),),
    )
    evidence = snapshot(
        (
            pad("J1.7", net="0V_PWM_1"),
            pad("J2.7", footprint="Synthetic:WrongDB9", dnp=True),
        )
    )
    result = checks_for(requirement, evidence)
    assert result["pcb-return-paths/pwm-return/pad/J1.7"].status == "FAIL"
    assert result["pcb-return-paths/pwm-return/pad/J2.7"].status == "FAIL"
