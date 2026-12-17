"""Stable fingerprints for authored native DRC maps."""

import hashlib

from .pcb_drc_models import PcbDifferentialPairRuleMap, PcbSignalPathRuleMap


def drc_map_sha256(requirements: PcbDifferentialPairRuleMap | PcbSignalPathRuleMap) -> str:
    """Preserve existing map identities when the optional policy is disabled."""
    excluded: set[str] = (
        {"require_explicit_error"} if not requirements.require_explicit_error else set()
    )
    return hashlib.sha256(
        requirements.model_dump_json(exclude=excluded).encode("utf-8")
    ).hexdigest()
