"""Transitive authored pin relationship consistency."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.evidence_lint]


def _rule(id, topology, pins, net=None):
    return PinRelationshipRule(
        id=id, basis="Synthetic intent", topology=topology, pins=pins, net=net
    )


def _analysis(*rules):
    return PinConnectivityAnalysis(basis="Synthetic relationships", rules=rules)


def test_transitive_common_conflicts_with_separation():
    with pytest.raises(ValidationError, match="must share a net"):
        _analysis(
            _rule("first", "common_net", ("J1.1", "J2.1")),
            _rule("second", "common_net", ("j2.1", "J3.1")),
            _rule("separate", "separate_nets", ("J1.1", "J3.1")),
        )


def test_transitive_common_conflicts_with_named_nets():
    with pytest.raises(ValidationError, match="conflict on exact net names"):
        _analysis(
            _rule("first", "common_net", ("J1.1", "J2.1"), "RETURN"),
            _rule("second", "common_net", ("J2.1", "J3.1")),
            _rule("third", "common_net", ("J3.1", "J4.1"), "ISOLATED"),
        )


def test_independent_domains_and_consistent_chains_are_valid():
    result = _analysis(
        _rule("first", "common_net", ("J1.1", "J2.1"), "RETURN"),
        _rule("second", "common_net", ("J2.1", "J3.1")),
        _rule("separate", "separate_nets", ("J1.1", "J4.1")),
    )
    assert len(result.rules) == 3
