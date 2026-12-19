"""Keep net-class dimension evidence independent of assignment metadata."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_netclass_references import (
    pcb_netclass_definitions,
    undefined_netclass_references,
)
from kicad_tooling.hwrepo.pcb_netclass_track_width import under_minimum_netclass_track_widths

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def test_invalid_assignment_does_not_hide_dimension_evidence() -> None:
    document = json.dumps(
        {
            "net_settings": {
                "classes": [{"name": "Power", "track_width": 0.1}],
                "netclass_assignments": {"NET": "invalid"},
            },
            "board": {"design_settings": {"rules": {"min_track_width": 0.2}}},
        }
    )
    (width,) = under_minimum_netclass_track_widths(document)
    assert (width.name, width.width_nm, width.minimum_nm) == ("Power", 100_000, 200_000)
    with pytest.raises(ValueError):
        undefined_netclass_references(document)


def test_invalid_class_inventory_is_rejected() -> None:
    document = '{"net_settings":{"classes":[{"name":"A"},{"name":"A"}]}}'
    with pytest.raises(ValueError, match="unique"):
        pcb_netclass_definitions(document)


def test_invalid_dimension_does_not_hide_reference_evidence() -> None:
    document = json.dumps(
        {
            "net_settings": {
                "classes": [{"name": "Power", "track_width": "invalid"}],
                "netclass_assignments": {"NET": ["Missing"]},
            },
        }
    )
    (reference,) = undefined_netclass_references(document)
    assert (reference.selector, reference.netclass) == ("NET", "Missing")
    with pytest.raises(ValueError):
        pcb_netclass_definitions(document)
