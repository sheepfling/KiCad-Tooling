"""Native PCB snapshot capture wire-contract regressions."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.pcb_return_path_capture import _decode_native_snapshot_payload

pytestmark = [pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def test_snapshot_decoder_preserves_nested_json_values() -> None:
    observed = _decode_native_snapshot_payload(
        '{"board_sha256":"abc","rows":[{"value":null,"enabled":true}]}'
    )

    assert observed == {
        "board_sha256": "abc",
        "rows": [{"value": None, "enabled": True}],
    }


@pytest.mark.parametrize("raw", ("[]", '"snapshot"', "null", "1"))
def test_snapshot_decoder_rejects_non_object_roots(raw: str) -> None:
    with pytest.raises(TypeError, match="must have an object root"):
        _decode_native_snapshot_payload(raw)
