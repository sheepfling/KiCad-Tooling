"""Validate source identities for native power copper observations."""

from .contract_coach import pinned_image
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def power_copper_evidence_matches(
    snapshot: PcbConnectivitySnapshot | None,
    *,
    board_sha256: str,
    kicad_version: str,
    image: str,
    probe_sha256: str,
) -> bool:
    """Require the exact board, KiCad version, image, probe and refilled zones."""
    try:
        expected_image = pinned_image(image)
    except ValueError:
        return False
    return (
        snapshot is not None
        and snapshot.schema_version == "18"
        and snapshot.board_sha256 == board_sha256
        and snapshot.kicad_version == kicad_version
        and kicad_version.startswith("10.")
        and snapshot.image == expected_image
        and snapshot.probe_sha256 == probe_sha256
        and snapshot.zones_refilled
    )
