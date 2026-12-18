"""Validate reviewed via geometry against the pinned multilayer native fixture."""

from .hwrepo import pcb_return_path_capture
from .hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .hwrepo.pcb_return_path_checks import pcb_return_path_checks
from .hwrepo.pcb_return_path_models import PcbReturnDomainRequirement, PcbReturnPathsAnalysis
from .hwrepo.pcb_return_via_models import PcbReturnViaLimits
from .hwrepo.pcb_via_aspect import PcbViaAspectLimit
from .hwrepo.pcb_via_barrel_screen import PcbViaBarrelScreen
from .hwrepo.pcb_via_dc_loss import PcbViaDcLossLimit


def verify_native_return_via_geometry(
    domain: PcbReturnDomainRequirement,
    snapshot: PcbConnectivitySnapshot,
    *,
    board_sha256: str,
    kicad_version: str,
    image: str,
    failures: list[str],
) -> None:
    """Exercise native width, gap, spacing and drill boundaries independently."""
    cases = (
        (
            PcbReturnViaLimits(basis="Synthetic chain", maximum_stitch_hop_nm=1_000_000),
            "stitch-chain",
            "PASS",
        ),
        (
            PcbReturnViaLimits(basis="Synthetic chain", maximum_stitch_hop_nm=999_999),
            "stitch-chain",
            "FAIL",
        ),
        (
            PcbReturnViaLimits(basis="Synthetic gap", minimum_copper_gap_nm=200_000),
            "copper-gap",
            "PASS",
        ),
        (
            PcbReturnViaLimits(basis="Synthetic gap", minimum_copper_gap_nm=200_001),
            "copper-gap",
            "FAIL",
        ),
        (
            PcbReturnViaLimits(
                basis="Synthetic spacing", maximum_nearest_center_spacing_nm=1_000_000
            ),
            "nearest-center-spacing",
            "PASS",
        ),
        (
            PcbReturnViaLimits(
                basis="Synthetic spacing", maximum_nearest_center_spacing_nm=999_999
            ),
            "nearest-center-spacing",
            "FAIL",
        ),
        (
            PcbReturnViaLimits(
                basis="Synthetic aspect",
                aspect_limit=PcbViaAspectLimit(drill_depth_um=1500, maximum_ratio_milli=5000),
            ),
            "aspect-pass",
            "PASS",
        ),
        (
            PcbReturnViaLimits(
                basis="Synthetic aspect",
                aspect_limit=PcbViaAspectLimit(drill_depth_um=1501, maximum_ratio_milli=5000),
            ),
            "aspect-pass",
            "FAIL",
        ),
    )
    for limits, suffix, expected in cases:
        bounded = domain.model_copy(update={"via_limits": limits})
        rows = pcb_return_path_checks(
            PcbReturnPathsAnalysis(basis="Synthetic native geometry", domains=(bounded,)),
            snapshot,
            board_sha256=board_sha256,
            kicad_version=kicad_version,
            image=image,
            probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
        )
        via_rows = [row for row in rows if "/vias/" in row.id]
        if suffix != "aspect-pass":
            via_rows = [row for row in via_rows if row.id.endswith("/" + suffix)]
        else:
            via_rows = [
                row
                for row in via_rows
                if row.id.rsplit("/", 1)[-1] in {via.id for via in snapshot.vias}
            ]
        if not via_rows or any(row.status != expected for row in via_rows):
            failures.append(f"Native return via {suffix} did not establish {expected}.")
    verify_native_barrel_screen(domain, snapshot, board_sha256, kicad_version, image, failures)
    verify_native_via_allocation(domain, snapshot, board_sha256, kicad_version, image, failures)
    verify_native_endpoint_overrides(domain, snapshot, board_sha256, kicad_version, image, failures)


def verify_native_endpoint_overrides(
    domain: PcbReturnDomainRequirement,
    snapshot: PcbConnectivitySnapshot,
    board_sha256: str,
    kicad_version: str,
    image: str,
    failures: list[str],
) -> None:
    """Check per-pad radius and population boundaries on the multilayer fixture."""
    for radius, minimum, expected in (
        (5_000_000, 1, "PASS"),
        (4_999_999, 1, "FAIL"),
        (5_000_000, 2, "FAIL"),
    ):
        limits = PcbReturnViaLimits(
            basis="Synthetic native per-pad limits",
            maximum_endpoint_distance_nm=10_000_000,
            minimum_endpoint_via_count=1,
            require_same_net_endpoint_vias=True,
            endpoint_distance_overrides_nm={"J2.1": radius},
            endpoint_via_count_overrides={"J2.1": minimum},
        )
        bounded = domain.model_copy(update={"via_limits": limits})
        rows = pcb_return_path_checks(
            PcbReturnPathsAnalysis(basis="Synthetic native per-pad limits", domains=(bounded,)),
            snapshot,
            board_sha256=board_sha256,
            kicad_version=kicad_version,
            image=image,
            probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
        )
        count = next((row for row in rows if row.id.endswith("/endpoint-via-count/J2.1")), None)
        if count is None or count.status != expected:
            failures.append(f"Native J2.1 via count did not establish {expected} at {radius} nm.")


def verify_native_via_allocation(
    domain: PcbReturnDomainRequirement,
    snapshot: PcbConnectivitySnapshot,
    board_sha256: str,
    kicad_version: str,
    image: str,
    failures: list[str],
) -> None:
    """Check distinct geometric allocation on the native multilayer fixture."""
    count = len({(via.x_nm, via.y_nm) for via in snapshot.vias})
    if not count:
        failures.append("Native local via allocation requires observed vias.")
        return
    for minimum, expected in ((count // len(domain.endpoints), "PASS"), (count + 1, "FAIL")):
        if minimum < 1:
            failures.append("Native local via allocation requires enough distinct centers.")
            continue
        limits = PcbReturnViaLimits(
            basis="Synthetic native allocation",
            maximum_endpoint_distance_nm=100_000_000,
            minimum_endpoint_via_count=minimum,
            require_distinct_endpoint_via_allocation=True,
        )
        bounded = domain.model_copy(update={"via_limits": limits})
        rows = pcb_return_path_checks(
            PcbReturnPathsAnalysis(basis="Synthetic native allocation", domains=(bounded,)),
            snapshot,
            board_sha256=board_sha256,
            kicad_version=kicad_version,
            image=image,
            probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
        )
        allocation = next(
            (row for row in rows if row.id.endswith("/distinct-endpoint-via-allocation")), None
        )
        if allocation is None or allocation.status != expected:
            failures.append(f"Native via allocation did not establish {expected} at {minimum}.")


def verify_native_barrel_screen(
    domain: PcbReturnDomainRequirement,
    snapshot: PcbConnectivitySnapshot,
    board_sha256: str,
    kicad_version: str,
    image: str,
    failures: list[str],
) -> None:
    """Check the reviewed current boundary against native-observed drills."""
    for current, expected in ((2.15, "PASS"), (2.16, "FAIL")):
        screen = PcbViaBarrelScreen(
            basis="Synthetic native barrel",
            conditions="Uniform DC at reviewed temperature",
            maximum_current_per_via_a=current,
            minimum_radial_plating_nm=25_000,
            maximum_bore_reduction_nm=50_000,
            maximum_current_density_a_per_mm2=100,
        )
        bounded = domain.model_copy(
            update={
                "via_limits": PcbReturnViaLimits(basis="Synthetic barrel", barrel_screen=screen)
            }
        )
        rows = pcb_return_path_checks(
            PcbReturnPathsAnalysis(basis="Synthetic native barrel", domains=(bounded,)),
            snapshot,
            board_sha256=board_sha256,
            kicad_version=kicad_version,
            image=image,
            probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
        )
        barrel_rows = [row for row in rows if "/vias/barrel-current/" in row.id]
        if (
            len(barrel_rows) != len(snapshot.vias)
            or not barrel_rows
            or any(row.status != expected for row in barrel_rows)
        ):
            failures.append(
                f"Native return via barrel at {current} A did not establish {expected}."
            )
        loss = PcbViaDcLossLimit(
            basis="Synthetic native material",
            maximum_resistivity_nanoohm_m=20,
            maximum_barrel_length_um=1000,
            maximum_drop_v=0.0021 if expected == "PASS" else 0.0019,
        )
        bounded = domain.model_copy(
            update={
                "via_limits": PcbReturnViaLimits(
                    basis="Synthetic loss",
                    barrel_screen=screen.model_copy(update={"dc_loss_limit": loss}),
                )
            }
        )
        rows = pcb_return_path_checks(
            PcbReturnPathsAnalysis(basis="Synthetic native loss", domains=(bounded,)),
            snapshot,
            board_sha256=board_sha256,
            kicad_version=kicad_version,
            image=image,
            probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
        )
        loss_rows = [row for row in rows if "/vias/barrel-dc-loss/" in row.id]
        if (
            len(loss_rows) != len(snapshot.vias)
            or not loss_rows
            or any(row.status != expected for row in loss_rows)
        ):
            failures.append(f"Native return via DC loss did not establish {expected}.")
