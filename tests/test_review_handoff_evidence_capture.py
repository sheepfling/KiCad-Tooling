"""The review-handoff evidence capture keeps bytes bound to their snapshot links."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.evidence import digest_bytes
from kicad_tooling.hwrepo.review_handoff import HandoffEvidenceCapture
from kicad_tooling.hwrepo.review_handoff_models import HandoffEvidenceLink

pytestmark = pytest.mark.evidence_lint


def _link(
    content: bytes, *, snapshot: Literal["baseline", "candidate"] = "baseline"
) -> HandoffEvidenceLink:
    return HandoffEvidenceLink(
        snapshot=snapshot,
        source_path="build/overview.json",
        packet_file=f"{snapshot}/overview.json",
        sha256=digest_bytes(content),
    )


def test_capture_freezes_packet_bytes_and_keeps_matching_source_link() -> None:
    content = b"retained overview"
    link = _link(content)
    source_files = {link.packet_file: content}
    capture = HandoffEvidenceCapture("baseline", source_files, (link,), ())

    source_files[link.packet_file] = b"changed after capture"

    assert capture.packet_files[link.packet_file] == content
    assert capture.links == (link,)
    with pytest.raises(TypeError):
        capture.packet_files[link.packet_file] = b"mutation"


def test_capture_rejects_unlinked_changed_or_cross_snapshot_bytes() -> None:
    content = b"retained overview"
    link = _link(content)

    with pytest.raises(ValueError, match="match exactly"):
        HandoffEvidenceCapture("baseline", {}, (link,), ())
    with pytest.raises(ValueError, match="digest"):
        HandoffEvidenceCapture("baseline", {link.packet_file: b"changed"}, (link,), ())
    with pytest.raises(ValueError, match="different snapshot"):
        HandoffEvidenceCapture("candidate", {link.packet_file: content}, (link,), ())
