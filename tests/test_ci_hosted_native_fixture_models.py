"""Architecture contracts for source-bound native fixture evidence."""

from __future__ import annotations

import hashlib
import json
from collections.abc import MutableMapping
from typing import cast

import pytest

from kicad_tooling.ci_hosted_native_fixture_models import NativeNetlistRunEvidence
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract

pytestmark = pytest.mark.architecture


def test_native_netlist_evidence_retains_immutable_contract_snapshot() -> None:
    observed = NetlistContract(components={}, nets={})
    normalized = json.dumps(
        observed.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    evidence = NativeNetlistRunEvidence.from_contract(
        observed,
        netlist_sha256="a" * 64,
    )

    observed_nets = cast(MutableMapping[object, object], observed.nets)
    with pytest.raises(TypeError):
        observed_nets["GND"] = ()

    returned_contract = evidence.contract
    returned_nets = cast(MutableMapping[object, object], returned_contract.nets)
    with pytest.raises(TypeError):
        returned_nets["VCC"] = ()

    assert "VCC" not in evidence.contract.nets
    assert evidence.contract.model_dump(mode="json")["nets"] == {}
    assert evidence.normalized_sha256 == hashlib.sha256(normalized).hexdigest()


def test_native_netlist_evidence_requires_raw_sha256_digest() -> None:
    with pytest.raises(ValueError, match="SHA-256"):
        NativeNetlistRunEvidence.from_contract(
            NetlistContract(components={}, nets={}),
            netlist_sha256="invalid",
        )
