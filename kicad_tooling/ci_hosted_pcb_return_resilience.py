"""Native fixture acceptance for return-via resilience."""

from pathlib import Path

from .hwrepo.evidence import digest
from .hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .hwrepo.pcb_return_path_capture import expected_probe_sha256
from .hwrepo.pcb_return_path_checks import pcb_return_path_checks
from .hwrepo.pcb_return_path_models import PcbReturnDomainRequirement, PcbReturnPathsAnalysis
from .hwrepo.pcb_return_via_models import PcbReturnViaLimits
from .hwrepo.pcb_via_bank_current import ViaBankCurrentScope


def native_return_resilience_failures(
    domain: PcbReturnDomainRequirement,
    snapshot: PcbConnectivitySnapshot,
    board: Path,
    version: str,
    image: str,
) -> tuple[str, ...]:
    """The two-center fixture cannot satisfy a three-center resilience policy."""
    limits = PcbReturnViaLimits(
        basis="Synthetic native single-center failure screen",
        maximum_stitch_hop_nm=1_000_000,
        require_redundant_stitch_hops=True,
        require_shared_layer_stitch_hops=True,
        maximum_endpoint_distance_nm=10_000_000,
        minimum_endpoint_via_count=1,
        require_distinct_endpoint_via_allocation=True,
        require_single_loss_endpoint_via_allocation=True,
        endpoint_via_loss_count=2,
        bank_current=ViaBankCurrentScope(
            maximum_bank_current_a=2,
            allowable_current_per_via_a=1,
            current_basis="Synthetic native bank load",
            allocation_basis="Synthetic equal allocation",
            unavailable_center_count=1,
        ),
    )
    bounded = domain.model_copy(update={"via_limits": limits})
    rows = pcb_return_path_checks(
        PcbReturnPathsAnalysis(basis="Synthetic resilience", domains=(bounded,)),
        snapshot,
        board_sha256=digest(board),
        kicad_version=version,
        image=image,
        probe_sha256=expected_probe_sha256(),
    )
    statuses = {row.id.rsplit("/", 1)[-1]: row.status for row in rows if "/vias/" in row.id}
    expected = {
        "stitch-chain": "PASS",
        "shared-layer-stitch-chain": "PASS",
        "redundant-stitch-hops": "FAIL",
        "shared-layer-redundant-stitch-hops": "FAIL",
        "distinct-endpoint-via-allocation": "PASS",
        "single-loss-endpoint-via-allocation": "FAIL",
        "multiple-loss-endpoint-via-allocation": "FAIL",
        "bank-current": "PASS",
        "surviving-bank-current": "FAIL",
    }
    return tuple(
        f"Native resilience {key}: expected {status}, observed {statuses.get(key)}"
        for key, status in expected.items()
        if statuses.get(key) != status
    )
