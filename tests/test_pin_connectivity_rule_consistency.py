"""Reject internally contradictory authored pin-relationship contracts."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.connector_lint]

_Topology = Literal["common_net", "separate_nets", "assigned", "unconnected"]


def _rule(
    identifier: str,
    topology: _Topology,
    pins: tuple[str, ...],
    *,
    net: str | None = None,
) -> PinRelationshipRule:
    return PinRelationshipRule(
        id=identifier,
        basis=f"Synthetic authored basis for {identifier}.",
        topology=topology,
        pins=pins,
        net=net,
    )


def _analysis(*rules: PinRelationshipRule) -> PinConnectivityAnalysis:
    return PinConnectivityAnalysis(
        basis="Synthetic authored connector pin-relationship requirements.",
        rules=rules,
    )


@pytest.mark.parametrize(
    ("first", "second", "reason"),
    (
        (
            _rule("common-returns", "common_net", ("J1.1", "J2.1")),
            _rule("separate-returns", "separate_nets", ("J1.1", "J2.1")),
            "share and separate",
        ),
        (
            _rule("return-domain", "common_net", ("J1.1", "J2.1"), net="RETURN"),
            _rule("shield-domain", "common_net", ("J1.1", "J3.1"), net="SHIELD"),
            "different net names",
        ),
        (
            _rule("assigned-supply", "assigned", ("J1.1",)),
            _rule("open-supply", "unconnected", ("J1.1",)),
            "unconnected requirement",
        ),
        (
            _rule("separate-signals", "separate_nets", ("J1.1", "J1.2")),
            _rule("open-signal", "unconnected", ("J1.2",)),
            "unconnected requirement",
        ),
    ),
)
def test_contradictory_authored_pin_rules_are_rejected(
    first: PinRelationshipRule,
    second: PinRelationshipRule,
    reason: str,
) -> None:
    with pytest.raises(ValidationError) as error:
        _analysis(first, second)

    message = str(error.value)
    assert first.id in message
    assert second.id in message
    assert reason in message


def test_compatible_overlapping_rules_and_repeated_open_dispositions_are_allowed() -> None:
    analysis = _analysis(
        _rule("return-domain", "common_net", ("J1.1", "J2.1"), net="RETURN"),
        _rule("return-subset", "common_net", ("j2.1", "J3.1"), net="RETURN"),
        _rule("differential-pair", "separate_nets", ("J2.1", "J2.2")),
        _rule("assigned-contact", "assigned", ("J2.1",)),
        _rule("reserved-contact", "unconnected", ("J4.1",)),
        _rule("reserved-contact-again", "unconnected", ("J4.1",)),
    )

    assert len(analysis.rules) == 6
