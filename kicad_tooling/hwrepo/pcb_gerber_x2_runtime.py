"""Exact optional parser and geometry runtime used by the X2 export lane."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from .pcb_gerber_x2_errors import IncompleteGerberEvidence

GERBONARA_VERSION = "1.5.0"
SHAPELY_VERSION = "2.1.2"


def require_pcb_gerber_x2_runtime() -> tuple[str, str]:
    """Require the only parser/geometry versions exercised by synthetic controls."""
    try:
        gerbonara = version("gerbonara")
        shapely = version("shapely")
    except PackageNotFoundError as exc:
        raise IncompleteGerberEvidence(
            "Install the pcb-export-lint extra to inspect Gerber X2 geometry"
        ) from exc
    if gerbonara != GERBONARA_VERSION or shapely != SHAPELY_VERSION:
        raise IncompleteGerberEvidence(
            "Unsupported Gerber geometry runtime: "
            f"expected gerbonara {GERBONARA_VERSION} and shapely {SHAPELY_VERSION}; "
            f"found {gerbonara} and {shapely}"
        )
    return gerbonara, shapely
