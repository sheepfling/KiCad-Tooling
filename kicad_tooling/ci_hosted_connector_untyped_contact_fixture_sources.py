"""Synthetic native source manifest for open untyped connector contacts."""

from __future__ import annotations

from pathlib import Path


def connector_untyped_contact_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return named source fixtures for the untyped connector contact rule."""
    directory = fixture_root / "untyped-connector-contact-native"
    return {
        "untyped-free-open": directory / "free-open.kicad_sch",
        "untyped-free-assigned": directory / "free-assigned.kicad_sch",
        "untyped-unspecified-open": directory / "unspecified-open.kicad_sch",
        "untyped-unspecified-assigned": directory / "unspecified-assigned.kicad_sch",
    }


CONNECTOR_UNTYPED_CONTACT_FIXTURE_SOURCE_HASHES = {
    "untyped-free-open": "ea0b5fff31ed002998f1b6c3056fcc8bb132002334abac3eb3a9efd3a2267cb0",
    "untyped-free-assigned": "b0c603e193bf2fe513fc2eddf21da81459c8f295da4039a12a9cda31c0e86a07",
    "untyped-unspecified-open": "6141f97e6b003e414e2e598567d5a718d5572ed383b0b252d7f54a99beb59179",
    "untyped-unspecified-assigned": "c491179575675c4dcf6dbff939ee854aee3d179f0664a8365b751853ea389950",
}
