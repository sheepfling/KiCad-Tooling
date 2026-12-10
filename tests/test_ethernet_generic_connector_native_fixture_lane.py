"""Digest-pinned KiCad exports for generic Ethernet connector review."""

from __future__ import annotations

import os

import pytest

from kicad_tooling.ci_hosted_ethernet_generic_connector_lane import (
    ethernet_generic_connector_fixture_lane,
)
from kicad_tooling.ci_hosted_support import HostedLog, tooling_checkout_root
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "bus.ethernet_generic_connector_pair_review"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_ETHERNET_GENERIC_CONNECTOR_FIXTURES") != "1",
    reason="native Ethernet generic-connector fixtures run in the digest-pinned interface lane",
)
@pytest.mark.parametrize(
    ("version", "image"),
    tuple(PINNED_NATIVE_KICAD_IMAGES.items()),
    ids=tuple(f"kicad-{version}" for version in PINNED_NATIVE_KICAD_IMAGES),
)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_generic_connector_fault_and_named_control(version: str, image: str) -> None:
    root = tooling_checkout_root()
    log = HostedLog(root, f"native-ethernet-generic-connector-{version}")
    ethernet_generic_connector_fixture_lane(root, version=version, image=image, log=log)
