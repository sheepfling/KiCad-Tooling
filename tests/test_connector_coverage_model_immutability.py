"""Connector policy and coverage maps stay stable after model admission."""

from __future__ import annotations

import json
from collections.abc import MutableMapping
from typing import cast

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorInterfaceReview,
)

pytestmark = pytest.mark.connector_lint


def test_authored_pin_decisions_are_copied_frozen_and_serialized_as_dicts() -> None:
    pin_map = {"1": "J1.1"}
    unlisted_reasons = {"J1.2": "No interface contact is assigned"}
    unconnected_reasons = {"J1.1": "Reserved in this product variant"}
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Reviewed pinout",
        interface_id="usb-port",
        pin_map=pin_map,
        unlisted_pin_reasons=unlisted_reasons,
        unconnected_pin_reasons=unconnected_reasons,
    )

    pin_map["1"] = "J1.9"
    unlisted_reasons["J1.2"] = "Changed after admission"
    unconnected_reasons.clear()

    assert review.pin_map == {"1": "J1.1"}
    assert review.unlisted_pin_reasons == {"J1.2": "No interface contact is assigned"}
    assert review.unconnected_pin_reasons == {"J1.1": "Reserved in this product variant"}
    with pytest.raises(TypeError):
        cast(MutableMapping[str, str], review.pin_map)["1"] = "J1.9"

    python_dump = review.model_dump(mode="python")
    json_dump = review.model_dump(mode="json")
    assert type(python_dump["pin_map"]) is dict
    assert python_dump["pin_map"] == json_dump["pin_map"] == {"1": "J1.1"}
    assert json.loads(review.model_dump_json())["unconnected_pin_reasons"] == {
        "J1.1": "Reserved in this product variant"
    }


def test_coverage_pin_maps_are_copied_frozen_and_keep_report_shape() -> None:
    interface_pin_map = {"1": "J1.1"}
    unlisted_reasons = {"J1.2": "No interface contact is assigned"}
    entry = ConnectorCoverageEntry(
        reference="J1",
        status="COVERED",
        interface_id="usb-port",
        interface_pin_map=interface_pin_map,
        unlisted_pin_reasons=unlisted_reasons,
    )

    interface_pin_map["1"] = "J1.9"
    unlisted_reasons.clear()

    assert entry.interface_pin_map == {"1": "J1.1"}
    assert entry.unlisted_pin_reasons == {"J1.2": "No interface contact is assigned"}
    with pytest.raises(TypeError):
        cast(MutableMapping[str, str], entry.interface_pin_map)["1"] = "J1.9"
    assert entry.model_dump(mode="python")["interface_pin_map"] == {"1": "J1.1"}
    assert entry.model_dump(mode="json")["unlisted_pin_reasons"] == {
        "J1.2": "No interface contact is assigned"
    }


def test_default_connector_maps_are_independent_between_records() -> None:
    first_review = ConnectorInterfaceReview(
        reference="J1",
        disposition="not_applicable",
        basis="Not a user connector",
    )
    second_review = ConnectorInterfaceReview(
        reference="J2",
        disposition="not_applicable",
        basis="Not a user connector",
    )
    first_entry = ConnectorCoverageEntry(reference="J1", status="UNDECLARED")
    second_entry = ConnectorCoverageEntry(reference="J2", status="UNDECLARED")

    assert first_review.pin_map is not second_review.pin_map
    assert first_review.unlisted_pin_reasons is not second_review.unlisted_pin_reasons
    assert first_entry.interface_pin_map is not second_entry.interface_pin_map
    assert first_entry.unlisted_pin_reasons is not second_entry.unlisted_pin_reasons
