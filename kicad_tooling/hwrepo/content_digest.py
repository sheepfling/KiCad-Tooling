"""Hash content that has already been captured as bytes."""

from __future__ import annotations

import hashlib


def digest_bytes(content: bytes) -> str:
    """Return the canonical SHA-256 digest for captured content."""
    return hashlib.sha256(content).hexdigest()
