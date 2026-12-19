"""Check fanout contracts against independently forced net participants."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("allowlist", (False, True))
def test_forced_named_peer_cannot_exceed_fanout(allowlist: bool) -> None:
    anchor = PinRelationshipRule(
        id="anchor",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        allowed_nets=("A",),
        allowed_peer_pins=("J2.1",) if allowlist else (),
        maximum_external_pins=None if allowlist else 0,
    )
    extra = PinRelationshipRule(
        id="extra", basis="Synthetic", topology="assigned", pins=("U1.1",), allowed_nets=("A",)
    )
    for rules in ((anchor, extra), (extra, anchor)):
        with pytest.raises(ValidationError, match="guaranteed common-net peers|fanout ceiling"):
            PinConnectivityAnalysis(basis="Synthetic", rules=rules)
    other = extra.model_copy(update={"allowed_nets": ("B",)})
    assert PinConnectivityAnalysis(basis="Synthetic", rules=(anchor, other))
